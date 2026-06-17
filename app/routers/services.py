import socket

import httpx
import markdown
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from dependencies.auth import require_admin_user, require_authenticated_user
from state import get_services_repository

services_router = APIRouter(tags=["services"])
templates = Jinja2Templates(directory="templates")


@services_router.get("/", response_class=HTMLResponse)
async def read_root(request: Request, current_user=Depends(require_authenticated_user)):
    services = await get_services_repository().load_services()
    for service in services:
        service["description_html"] = markdown.markdown(service.get("description", ""))

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "services": services,
            "current_user": current_user,
            "is_admin": current_user.get("role") == "admin",
        },
    )


@services_router.get("/edit/{service_id}", response_class=HTMLResponse)
async def edit_service_get(
    request: Request,
    service_id: str,
    current_user=Depends(require_admin_user),
):
    service = await get_services_repository().get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    return templates.TemplateResponse(
        "edit.html",
        {
            "request": request,
            "service": service,
            "current_user": current_user,
        },
    )


@services_router.post("/edit/{service_id}")
async def edit_service_post(
    service_id: str,
    description: str = Form(...),
    current_user=Depends(require_admin_user),
):
    result = await get_services_repository().update_service_description(service_id, description)
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Service not found")
    return RedirectResponse(url="/", status_code=303)


@services_router.get("/api/status/{service_id}")
async def check_status(service_id: str, current_user=Depends(require_authenticated_user)):
    service = await get_services_repository().get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    is_up = False
    service_type = service.get("type", "http")
    address = service.get("address", "")

    try:
        if service_type == "http":
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(address)
                is_up = response.status_code < 400
        elif service_type == "tcp":
            host, port = address.split(":")
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3.0)
            result = sock.connect_ex((host, int(port)))
            is_up = result == 0
            sock.close()
    except Exception:
        is_up = False

    return {"id": service_id, "status": "up" if is_up else "down"}