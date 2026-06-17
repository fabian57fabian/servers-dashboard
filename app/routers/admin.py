import asyncio

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from dependencies.auth import hash_password, require_admin_user
from state import get_services_repository, get_users_repository

admin_router = APIRouter(tags=["admin"])
templates = Jinja2Templates(directory="templates")


async def render_admin_console(request: Request, current_user, error: str | None = None, status_code: int = 200):
    users, services = await asyncio.gather(
        get_users_repository().list_users(),
        get_services_repository().load_services(),
    )
    return templates.TemplateResponse(
        "admin_console.html",
        {
            "request": request,
            "current_user": current_user,
            "users": users,
            "services": services,
            "error": error,
        },
        status_code=status_code,
    )


@admin_router.get("/admin", response_class=HTMLResponse)
async def admin_console(request: Request, current_user=Depends(require_admin_user)):
    return await render_admin_console(request, current_user)


@admin_router.post("/admin/users", response_class=HTMLResponse)
async def create_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form("user"),
    current_user=Depends(require_admin_user),
):
    if role not in {"user", "admin"}:
        return await render_admin_console(
            request,
            current_user,
            error="Role must be either user or admin.",
            status_code=400,
        )

    try:
        await get_users_repository().create_user(username, hash_password(password), role=role)
    except ValueError as exc:
        return await render_admin_console(request, current_user, error=str(exc), status_code=400)

    return RedirectResponse(url="/admin", status_code=303)


@admin_router.post("/admin/services", response_class=HTMLResponse)
async def create_service(
    request: Request,
    name: str = Form(...),
    type: str = Form(...),
    address: str = Form(...),
    description: str = Form(""),
    link: str = Form(""),
    current_user=Depends(require_admin_user),
):
    try:
        await get_services_repository().create_service(name, type, address, description=description, link=link)
    except ValueError as exc:
        return await render_admin_console(request, current_user, error=str(exc), status_code=400)

    return RedirectResponse(url="/admin", status_code=303)


@admin_router.post("/admin/services/{service_id}/delete", response_class=HTMLResponse)
async def delete_service(
    request: Request,
    service_id: str,
    current_user=Depends(require_admin_user),
):
    result = await get_services_repository().delete_service(service_id)
    if result.deleted_count == 0:
        return await render_admin_console(request, current_user, error="Service not found.", status_code=404)

    return RedirectResponse(url="/admin", status_code=303)