from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from dependencies.auth import (
    SESSION_ROLE_KEY,
    SESSION_USER_ID_KEY,
    get_current_user,
    verify_password,
)
from state import get_users_repository

auth_router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory="templates")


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
    users_repository = get_users_repository()
    user = await users_repository.get_auth_user_by_username(username)

    if user is None or not verify_password(password, user.get("password_hash", "")):
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "error": "Invalid username or password",
                "username": username,
            },
            status_code=400,
        )

    request.session[SESSION_USER_ID_KEY] = user["id"]
    request.session[SESSION_ROLE_KEY] = user.get("role", "user")
    return RedirectResponse(url="/", status_code=303)


@auth_router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)