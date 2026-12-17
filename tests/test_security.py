import pytest

from config import ConfigError, load_settings, validate_bootstrap_password
from dependencies.auth import PASSWORD_ALGORITHM, hash_password, needs_rehash
from dependencies.rate_limit import FailureRateLimiter
from repositories.mcp_keys_repository import McpKeysRepository


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("SECRET_KEY", "SESSION_SECRET_KEY", "COOKIE_SECURE", "SESSION_MAX_AGE"):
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


def test_needs_rehash_detects_old_hashes():
    assert not needs_rehash(hash_password("secret"))
    assert needs_rehash(f"{PASSWORD_ALGORITHM}$120000$00$00")
    assert needs_rehash("garbage")


def test_rate_limiter_blocks_after_max_failures_and_resets():
    limiter = FailureRateLimiter(max_failures=2, window_seconds=60)
    assert not limiter.is_blocked("k")
    limiter.register_failure("k")
    assert not limiter.is_blocked("k")
    limiter.register_failure("k")
    assert limiter.is_blocked("k")
    assert not limiter.is_blocked("other")
    limiter.reset("k")
    assert not limiter.is_blocked("k")


def test_mcp_key_parsing_and_hashing():
    split = McpKeysRepository._split_key
    assert split("mcp_abc123.s3cret") == ("abc123", "s3cret")
    for invalid in (None, "", "abc.def", "mcp_noseparator", "mcp_.secret", "mcp_id.", "mcp_a.b" + "x" * 300):
        assert split(invalid) is None

    # No Mongo connection is made until the first query
    repo = McpKeysRepository("mongodb://localhost:1", "db", "k" * 40)
    other = McpKeysRepository("mongodb://localhost:1", "db", "z" * 40)
    assert repo._hash_secret("s") == repo._hash_secret("s")
    assert repo._hash_secret("s") != repo._hash_secret("t")
    assert repo._hash_secret("s") != other._hash_secret("s")
