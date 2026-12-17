import hashlib
import hmac
import logging
import os
from dataclasses import dataclass

logger = logging.getLogger("servers_dashboard.config")

MIN_SECRET_KEY_LENGTH = 32
MIN_ADMIN_PASSWORD_LENGTH = 8
INSECURE_ADMIN_PASSWORDS = {"admin", "admin123", "password", "change-me", "changeme"}


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    secret_key: str
    cookie_secure: bool
    session_max_age: int


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if parsed <= 0:
        raise ConfigError(f"{name} must be greater than zero")
    return parsed


def load_settings() -> Settings:
    secret_key = (os.getenv("SECRET_KEY") or "").strip()
    if not secret_key:
        legacy = (os.getenv("SESSION_SECRET_KEY") or "").strip()
        if legacy:
            logger.warning("SESSION_SECRET_KEY is deprecated, use SECRET_KEY instead")
            secret_key = legacy

    if len(secret_key) < MIN_SECRET_KEY_LENGTH:
        raise ConfigError(
            f"SECRET_KEY must be set and at least {MIN_SECRET_KEY_LENGTH} characters long. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )

    return Settings(
        secret_key=secret_key,
        cookie_secure=_env_bool("COOKIE_SECURE", False),
        session_max_age=_env_int("SESSION_MAX_AGE", 60 * 60 * 12),
    )


def derive_key(secret_key: str, purpose: str) -> bytes:
    """Derive an independent sub-key so SECRET_KEY is never used directly for different purposes."""
    return hmac.new(secret_key.encode(), f"servers-dashboard:{purpose}".encode(), hashlib.sha256).digest()


def validate_bootstrap_password(password: str | None) -> str:
    if (
        not password
        or len(password) < MIN_ADMIN_PASSWORD_LENGTH
        or password.lower() in INSECURE_ADMIN_PASSWORDS
    ):
        raise ConfigError(
            "INITIAL_ADMIN_PASSWORD must be set to a non-default password of at least "
            f"{MIN_ADMIN_PASSWORD_LENGTH} characters to create the first admin account"
        )
    return password
