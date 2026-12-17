import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request

from state import get_sessions_repository, get_users_repository

SESSION_ID_KEY = "sid"
LEGACY_PASSWORD_ALGORITHM = "pbkdf2_sha256"
ARGON2_PREFIX = "$argon2id$"
DUMMY_PASSWORD_HASH = None

# argon2id with the library's current recommended parameters
password_hasher = PasswordHasher()


def hash_password(password):
    return password_hasher.hash(password)


def _verify_legacy_pbkdf2(plain_password, password_hash):
    try:
        algorithm, iterations_text, salt_hex, digest_hex = password_hash.split("$", 3)
        if algorithm != LEGACY_PASSWORD_ALGORITHM:
            return False

        calculated_digest = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations_text),
        ).hex()
        return hmac.compare_digest(calculated_digest, digest_hex)
    except Exception:
        return False


def verify_password(plain_password, password_hash):
    if password_hash.startswith(ARGON2_PREFIX):
        try:
            return password_hasher.verify(password_hash, plain_password)
        except (VerificationError, InvalidHashError):
            return False
    # Legacy hashes are still accepted and upgraded to argon2id at the next login
    return _verify_legacy_pbkdf2(plain_password, password_hash)


def needs_rehash(password_hash):
    if not password_hash.startswith(ARGON2_PREFIX):
        return True
    try:
        return password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def get_dummy_password_hash():
    global DUMMY_PASSWORD_HASH
    if DUMMY_PASSWORD_HASH is None:
        DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))
    return DUMMY_PASSWORD_HASH


async def get_current_user(request: Request):
    """Validates the cookie's sid against the server-side session store; the role is read from the DB."""
    sid = request.session.get(SESSION_ID_KEY)
    if not sid:
        return None

    sessions_repository = get_sessions_repository()
    user_id = await sessions_repository.get_user_id(sid)
    user = await get_users_repository().get_user_by_id(user_id) if user_id else None
    if user is None:
        if user_id:
            await sessions_repository.delete_session(sid)
        request.session.pop(SESSION_ID_KEY, None)
    return user


async def require_authenticated_user(request: Request):
    current_user = await get_current_user(request)
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


async def require_admin_user(current_user=Depends(require_authenticated_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user