import asyncio
from fastapi import APIRouter, Body, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError
from fastapi.responses import JSONResponse

from ai.services_ai import AIServicesPreviewRequest, AIServicesPreviewResponse, preview_ai_services
from dependencies.auth import hash_password, require_admin_user
from state import get_mcp_keys_repository, get_services_repository, get_users_repository
from templating import templates

admin_router = APIRouter(tags=["admin"])


class McpKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)


async def render_admin_console(request: Request, current_user, error: str | None = None, status_code: int = 200):
    users, services, mcp_keys = await asyncio.gather(
        get_users_repository().list_users(),
        get_services_repository().load_services(),
        get_mcp_keys_repository().list_keys(),
    )
    return templates.TemplateResponse(
        "admin_console.html",
        {
            "request": request,
            "current_user": current_user,
            "users": users,
            "services": services,
            "mcp_keys": mcp_keys,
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
        password_hash = await asyncio.to_thread(hash_password, password)
        await get_users_repository().create_user(username, password_hash, role=role)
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
    link: str | None = Form(None),
    tags: str | None = Form(None),
    current_user=Depends(require_admin_user),
):
    try:
        # If link not provided, fallback to address
        final_link = (link or address).strip()
        # Parse tags from comma-separated string
        parsed_tags = [] if tags is None else [t.strip() for t in tags.split(",") if t.strip()]
        await get_services_repository().create_service(name, type, address, description=description, link=final_link, tags=parsed_tags)
    except ValueError as exc:
        return await render_admin_console(request, current_user, error=str(exc), status_code=400)
    except DuplicateKeyError:
        return await render_admin_console(request, current_user, error="Service name already exists.", status_code=400)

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


@admin_router.get("/admin/export_config", response_class=JSONResponse)
async def export_config(current_user=Depends(require_admin_user)):
    services = await get_services_repository().load_services()
    payload = {"service_count": len(services), "services": services}
    resp = JSONResponse(content=payload)
    resp.headers["Content-Disposition"] = "attachment; filename=services_config.json"
    return resp


@admin_router.post("/admin/import_config", response_class=HTMLResponse)
async def import_config(request: Request, current_user=Depends(require_admin_user)):
    # Accept JSON payload in request body: {"services": [ {name, type, address, description, link}, ... ]}
    try:
        payload = await request.json()
    except Exception:
        return await render_admin_console(request, current_user, error="Invalid JSON payload.", status_code=400)

    services_to_import = payload.get("services", []) if isinstance(payload, dict) else []
    repo = get_services_repository()
    created = 0
    skipped = 0
    for svc in services_to_import:
        name = (svc.get("name") or "").strip()
        if not name:
            skipped += 1
            continue
        existing = await repo.find_by_name(name)
        if existing:
            skipped += 1
            continue
        try:
            # If link is missing, default to address for imported services as well
            link_value = svc.get("link") or svc.get("address") or ""
            # Parse tags from import payload (can be list or comma-separated string)
            tags_from_import = svc.get("tags", [])
            if isinstance(tags_from_import, str):
                parsed_tags = [t.strip() for t in tags_from_import.split(",") if t.strip()]
            elif isinstance(tags_from_import, list):
                parsed_tags = tags_from_import
            else:
                parsed_tags = []
            await repo.create_service(
                svc.get("name"),
                svc.get("type"),
                svc.get("address"),
                description=svc.get("description", ""),
                link=link_value,
                tags=parsed_tags,
            )
            created += 1
        except ValueError:
            # Validation error for a single item; skip and continue
            skipped += 1
            continue

    message = f"Imported: {created}; Skipped: {skipped}"
    return await render_admin_console(request, current_user, error=message, status_code=200)


@admin_router.post("/admin/services/ai/preview", response_class=JSONResponse, response_model=AIServicesPreviewResponse)
async def preview_ai_services_route(
    payload: AIServicesPreviewRequest = Body(...),
    current_user=Depends(require_admin_user),
):
    existing_services = await get_services_repository().load_services()
    return await preview_ai_services(existing_services, payload.docker_ps_text, payload.server_target)


@admin_router.get("/api/admin/mcp-keys", response_class=JSONResponse)
async def list_mcp_keys(current_user=Depends(require_admin_user)):
    return {"keys": await get_mcp_keys_repository().list_keys()}


@admin_router.post("/api/admin/mcp-keys", response_class=JSONResponse, status_code=201)
async def create_mcp_key(payload: McpKeyCreate, current_user=Depends(require_admin_user)):
    try:
        key, api_key = await get_mcp_keys_repository().create_key(payload.name, current_user["username"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # The plaintext key is returned only here and is never retrievable again
    return {"key": key, "api_key": api_key}


@admin_router.post("/api/admin/mcp-keys/{key_id}/rotate", response_class=JSONResponse)
async def rotate_mcp_key(key_id: str, current_user=Depends(require_admin_user)):
    rotated = await get_mcp_keys_repository().rotate_key(key_id)
    if rotated is None:
        raise HTTPException(status_code=404, detail="MCP key not found")
    key, api_key = rotated
    return {"key": key, "api_key": api_key}


@admin_router.delete("/api/admin/mcp-keys/{key_id}", response_class=JSONResponse)
async def delete_mcp_key(key_id: str, current_user=Depends(require_admin_user)):
    if not await get_mcp_keys_repository().delete_key(key_id):
        raise HTTPException(status_code=404, detail="MCP key not found")
    return {"deleted": True}
