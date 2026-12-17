import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request

from state import get_users_repository

SESSION_USER_ID_KEY = "user_id"
SESSION_ROLE_KEY = "role"
PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 600_000
DUMMY_PASSWORD_HASH = None


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    return f"{PASSWORD_ALGORITHM}${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(plain_password, password_hash):
    try:
        algorithm, iterations_text, salt_hex, digest_hex = password_hash.split("$", 3)
        if algorithm != PASSWORD_ALGORITHM:
            return False

        iterations = int(iterations_text)
        calculated_digest = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        ).hex()
        return hmac.compare_digest(calculated_digest, digest_hex)
    except Exception:
        return False


def needs_rehash(password_hash):
    try:
        algorithm, iterations_text, _, _ = password_hash.split("$", 3)
        return algorithm != PASSWORD_ALGORITHM or int(iterations_text) < PASSWORD_ITERATIONS
    except Exception:
        return True


def get_dummy_password_hash():
    global DUMMY_PASSWORD_HASH
    if DUMMY_PASSWORD_HASH is None:
        DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))
    return DUMMY_PASSWORD_HASH


async def get_current_user(request: Request):
    user_id = request.session.get(SESSION_USER_ID_KEY)
    if not user_id:
        return None

    users_repository = get_users_repository()
    return await users_repository.get_user_by_id(user_id)


async def require_authenticated_user(request: Request):
    current_user = await get_current_user(request)
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


async def require_admin_user(current_user=Depends(require_authenticated_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user