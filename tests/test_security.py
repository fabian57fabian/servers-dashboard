import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from config import ConfigError, load_settings, validate_bootstrap_password
from dependencies.auth import get_dummy_password_hash, hash_password, needs_rehash, verify_password
from repositories.login_attempts_repository import attempt_key
from repositories.mcp_keys_repository import McpKeysRepository
from repositories.sessions_repository import hash_sid, is_session_active, should_touch

LEGACY_PBKDF2_HASH = (
    "pbkdf2_sha256$600000$00112233445566778899aabbccddeeff$"
    + hashlib.pbkdf2_hmac("sha256", b"legacy-pw", bytes.fromhex("00112233445566778899aabbccddeeff"), 600_000).hex()
)


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("SECRET_KEY", "SESSION_SECRET_KEY", "COOKIE_SECURE", "SESSION_MAX_AGE", "SESSION_IDLE_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_secret_key_is_required(clean_env):
    with pytest.raises(ConfigError):
        load_settings()
    clean_env.setenv("SECRET_KEY", "too-short")
    with pytest.raises(ConfigError):
        load_settings()


def test_secret_key_loaded_with_legacy_fallback(clean_env):
    clean_env.setenv("SESSION_SECRET_KEY", "x" * 40)
    settings = load_settings()
    assert settings.secret_key == "x" * 40
    assert settings.cookie_secure is False

    clean_env.setenv("SECRET_KEY", "y" * 40)
    clean_env.setenv("COOKIE_SECURE", "true")
    settings = load_settings()
    assert settings.secret_key == "y" * 40
    assert settings.cookie_secure is True


@pytest.mark.parametrize("password", [None, "", "short", "admin123", "Change-Me"])
def test_bootstrap_rejects_weak_passwords(password):
    with pytest.raises(ConfigError):
        validate_bootstrap_password(password)


def test_bootstrap_accepts_strong_password():
    assert validate_bootstrap_password("a-long-enough-password") == "a-long-enough-password"


def test_argon2_hash_verifies_and_is_current():
    password_hash = hash_password("secret")
    assert password_hash.startswith("$argon2id$")
    assert verify_password("secret", password_hash)
    assert not verify_password("other", password_hash)
    assert not needs_rehash(password_hash)


def test_legacy_pbkdf2_hash_still_verifies_but_needs_rehash():
    assert verify_password("legacy-pw", LEGACY_PBKDF2_HASH)
    assert not verify_password("wrong", LEGACY_PBKDF2_HASH)
    assert needs_rehash(LEGACY_PBKDF2_HASH)


def test_outdated_argon2_parameters_and_garbage_need_rehash():
    from argon2 import PasswordHasher

    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("secret")
    assert needs_rehash(weak)
    assert verify_password("secret", weak)
    assert needs_rehash("garbage")
    assert not verify_password("secret", "garbage")
    assert not verify_password("secret", "$argon2id$broken")


def test_dummy_hash_is_argon2():
    assert get_dummy_password_hash().startswith("$argon2id$")


def test_session_expiry_absolute_and_idle():
    now = datetime.now(timezone.utc)
    doc = {"expires_at": now + timedelta(hours=1), "last_seen_at": now - timedelta(minutes=10)}
    assert is_session_active(doc, now, idle_timeout=3600)
    assert not is_session_active(doc, now, idle_timeout=300)  # idle too long
    assert not is_session_active({**doc, "expires_at": now - timedelta(seconds=1)}, now, idle_timeout=3600)


def test_session_last_seen_update_is_throttled():
    now = datetime.now(timezone.utc)
    assert not should_touch({"last_seen_at": now - timedelta(seconds=5)}, now)
    assert should_touch({"last_seen_at": now - timedelta(minutes=5)}, now)


def test_sid_is_stored_hashed():
    assert hash_sid("abc") == hashlib.sha256(b"abc").hexdigest()
    assert hash_sid("abc") != "abc"


def test_login_attempt_key_is_normalized_and_fixed_size():
    assert attempt_key(" Admin ") == attempt_key("admin")
    assert attempt_key("admin") != attempt_key("other")
    assert len(attempt_key("x" * 10_000)) == 64


def test_mcp_key_parsing_and_hashing():
    split = McpKeysRepository._split_key
    assert split("mcp_abc123.s3cret") == ("abc123", "s3cret")
    for invalid in (None, "", "abc.def", "mcp_noseparator", "mcp_.secret", "mcp_id.", "mcp_a.b" + "x" * 300):
        assert split(invalid) is None

    # Plain SHA-256 of the secret: independent from SECRET_KEY, deterministic
    assert McpKeysRepository._hash_secret("s") == hashlib.sha256(b"s").hexdigest()
    assert McpKeysRepository._hash_secret("s") != McpKeysRepository._hash_secret("t")
