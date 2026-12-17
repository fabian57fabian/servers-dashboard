import secrets

from fastapi import HTTPException, Request

CSRF_SESSION_KEY = "csrf_token"
CSRF_HEADER = "x-csrf-token"
CSRF_FORM_FIELD = "csrf_token"
CSRF_FAILED_DETAIL = "CSRF validation failed"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
FORM_CONTENT_TYPES = ("application/x-www-form-urlencoded", "multipart/form-data")


def get_csrf_token(request: Request) -> str:
    token = request.session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        request.session[CSRF_SESSION_KEY] = token
    return token


def rotate_csrf_token(request: Request) -> str:
    token = secrets.token_urlsafe(32)
    request.session[CSRF_SESSION_KEY] = token
    return token


def csrf_context(request: Request) -> dict:
    return {"csrf_token": get_csrf_token(request)}


async def verify_csrf(request: Request) -> None:
    """Router-level dependency: unsafe methods must echo the session token (header or form field)."""
    if request.method in SAFE_METHODS:
        return

    expected = request.session.get(CSRF_SESSION_KEY)
    supplied = request.headers.get(CSRF_HEADER)
    if not supplied and request.headers.get("content-type", "").startswith(FORM_CONTENT_TYPES):
        form = await request.form()
        supplied = form.get(CSRF_FORM_FIELD)

    if not expected or not supplied or not secrets.compare_digest(str(supplied), expected):
        raise HTTPException(status_code=403, detail=CSRF_FAILED_DETAIL)

