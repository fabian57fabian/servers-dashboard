from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from dependencies.auth import hash_password, require_admin_user
from state import get_users_repository

admin_router = APIRouter(tags=["admin"])
templates = Jinja2Templates(directory="templates")


@admin_router.get("/admin", response_class=HTMLResponse)
async def admin_console(request: Request, current_user=Depends(require_admin_user)):
    users = await get_users_repository().list_users()
    return templates.TemplateResponse(
        "admin_console.html",
        {
            "request": request,
            "current_user": current_user,
            "users": users,
            "error": None,
        },
    )


@admin_router.post("/admin/users", response_class=HTMLResponse)
async def create_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form("user"),
    current_user=Depends(require_admin_user),
):
    if role not in {"user", "admin"}:
        users = await get_users_repository().list_users()
        return templates.TemplateResponse(
            "admin_console.html",
            {
                "request": request,
                "current_user": current_user,
                "users": users,
                "error": "Role must be either user or admin.",
            },
            status_code=400,
        )

    try:
        await get_users_repository().create_user(username, hash_password(password), role=role)
    except ValueError as exc:
        users = await get_users_repository().list_users()
        return templates.TemplateResponse(
            "admin_console.html",
            {
                "request": request,
                "current_user": current_user,
                "users": users,
                "error": str(exc),
            },
            status_code=400,
        )

    return RedirectResponse(url="/admin", status_code=303)