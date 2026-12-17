import asyncio

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from dependencies.auth import (
    SESSION_ID_KEY,
    get_current_user,
    get_dummy_password_hash,
    hash_password,
    needs_rehash,
    verify_password,
)
from dependencies.csrf import rotate_csrf_token
from state import get_login_attempts_repository, get_sessions_repository, get_users_repository
from templating import templates

auth_router = APIRouter(tags=["auth"])


def _login_error(request: Request, username: str, message: str, status_code: int):
    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": message, "username": username},
        status_code=status_code,
    )


@auth_router.get("/login", response_class=HTMLResponse)
async def login_form(request: Request):
    current_user = await get_current_user(request)
    if current_user is not None:
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "error": None,
            "username": "",
        },
    )


@auth_router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
    # Failures are counted per username only: the client IP is unreliable behind Docker/proxies
    attempts = get_login_attempts_repository()
    if await attempts.is_blocked(username):
        return _login_error(request, username, "Too many failed attempts. Try again later.", 429)

    users_repository = get_users_repository()
    user = await users_repository.get_auth_user_by_username(username)

    # Verify against a dummy hash for unknown users to keep response timing similar
    if user:
        password_hash = user.get("password_hash", "")
    else:
        password_hash = await asyncio.to_thread(get_dummy_password_hash)
    password_ok = await asyncio.to_thread(verify_password, password, password_hash)

    if user is None or not password_ok:
        await attempts.register_failure(username)
        return _login_error(request, username, "Invalid username or password", 400)

    await attempts.reset(username)
    if needs_rehash(password_hash):
        new_hash = await asyncio.to_thread(hash_password, password)
        await users_repository.update_password_hash(user["id"], new_hash)

    # Fresh server-side session and CSRF token; the previous session (if any) is revoked
    sessions = get_sessions_repository()
    await sessions.delete_session(request.session.get(SESSION_ID_KEY))
    sid = await sessions.create_session(user["id"])
    request.session.clear()
    request.session[SESSION_ID_KEY] = sid
    rotate_csrf_token(request)
    return RedirectResponse(url="/", status_code=303)


@auth_router.post("/logout")
async def logout(request: Request):
    await get_sessions_repository().delete_session(request.session.get(SESSION_ID_KEY))
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)