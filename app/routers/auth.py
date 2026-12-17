import asyncio

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from dependencies.auth import (
    SESSION_ROLE_KEY,
    SESSION_USER_ID_KEY,
    get_current_user,
    get_dummy_password_hash,
    hash_password,
    needs_rehash,
    verify_password,
)
from dependencies.rate_limit import client_ip, login_ip_limiter, login_user_limiter
from state import get_users_repository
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
    ip = client_ip(request)
    user_key = f"{ip}:{username.strip().lower()}"
    if login_ip_limiter.is_blocked(ip) or login_user_limiter.is_blocked(user_key):
        return _login_error(request, username, "Too many failed attempts. Try again later.", 429)

    users_repository = get_users_repository()
    user = await users_repository.get_auth_user_by_username(username)

    # Verify against a dummy hash for unknown users to keep response timing similar
    password_hash = user.get("password_hash", "") if user else get_dummy_password_hash()
    password_ok = await asyncio.to_thread(verify_password, password, password_hash)

    if user is None or not password_ok:
        login_ip_limiter.register_failure(ip)
        login_user_limiter.register_failure(user_key)
        return _login_error(request, username, "Invalid username or password", 400)

    login_user_limiter.reset(user_key)
    if needs_rehash(password_hash):
        new_hash = await asyncio.to_thread(hash_password, password)
        await users_repository.update_password_hash(user["id"], new_hash)

    # Drop any pre-login session state (including the CSRF token)
    request.session.clear()
    request.session[SESSION_USER_ID_KEY] = user["id"]
    request.session[SESSION_ROLE_KEY] = user.get("role", "user")
    return RedirectResponse(url="/", status_code=303)


@auth_router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)