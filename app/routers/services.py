import socket

import httpx
import markdown
from fastapi import APIRouter, Body, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pymongo.errors import DuplicateKeyError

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
    request: Request,
    service_id: str,
    name: str = Form(...),
    service_type: str = Form(...),
    address: str = Form(...),
    description: str = Form(""),
    link: str = Form(""),
    tags: str | None = Form(None),
    current_user=Depends(require_admin_user),
):
    try:
        # Parse tags from comma-separated string if provided
        parsed_tags = [] if tags is None else [t.strip() for t in tags.split(",") if t.strip()]
        result = await get_services_repository().update_service(
            service_id,
            name,
            service_type,
            address,
            description,
            link,
            parsed_tags,
        )
    except ValueError as exc:
        return templates.TemplateResponse(
            "edit.html",
            {
                "request": request,
                "service": {
                    "id": service_id,
                    "name": name,
                    "type": service_type,
                    "address": address,
                    "description": description,
                    "link": link,
                    "tags": parsed_tags if 'parsed_tags' in locals() else [],
                },
                "current_user": current_user,
                "error": str(exc),
            },
            status_code=400,
        )
    except DuplicateKeyError:
        return templates.TemplateResponse(
            "edit.html",
            {
                "request": request,
                "service": {
                    "id": service_id,
                    "name": name,
                    "type": service_type,
                    "address": address,
                    "description": description,
                    "link": link,
                    "tags": parsed_tags if 'parsed_tags' in locals() else [],
                },
                "current_user": current_user,
                "error": "Service name already exists.",
            },
            status_code=400,
        )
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


@services_router.get("/tags")
async def get_tags(current_user=Depends(require_authenticated_user)):
    # Return a deduplicated, sorted list of tags across all services
    services = await get_services_repository().load_services()
    tag_set = set()
    for svc in services:
        for t in svc.get("tags", []) or []:
            tag_set.add(t)
    return {"tags": sorted(tag_set)}


@services_router.patch("/api/services/{service_id}/tags")
async def update_service_tags(
    service_id: str,
    tags_data: dict = Body(...),
    current_user=Depends(require_authenticated_user),
):
    # Expect body: {"tags": ["tag1", "tag2"]}
    tags = tags_data.get("tags", [])
    if not isinstance(tags, list):
        raise HTTPException(status_code=400, detail="tags must be a list")
    
    # Deduplicate and trim whitespace
    cleaned_tags = list(set([t.strip() for t in tags if isinstance(t, str) and t.strip()]))
    
    # Get current service to check existence
    service = await get_services_repository().get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Update tags in Mongo directly
    result = await get_services_repository().collection.update_one(
        {"id": service_id},
        {"$set": {"tags": cleaned_tags}},
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Service not found")
    
    return {"id": service_id, "tags": cleaned_tags}