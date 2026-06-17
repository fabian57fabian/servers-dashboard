import os
import socket

import httpx
import markdown
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from repositories.services_repository import ServicesRepository

app = FastAPI(title="Service Dashboard")
templates = Jinja2Templates(directory="templates")

MONGODB_URI = os.getenv("MONGODB_URI", None)
MONGODB_DB = os.getenv("MONGODB_DB", None)
repository: ServicesRepository | None = None


def get_repository():
    if repository is None:
        raise RuntimeError("Mongo repository has not been initialized")
    return repository

@app.on_event("startup")
async def startup_event():
    global repository
    repository = ServicesRepository(MONGODB_URI, MONGODB_DB)
    await repository.initialize()

@app.on_event("shutdown")
async def shutdown_event():
    if repository is not None:
        repository.close()


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    services = await get_repository().load_services()
    # Pre-render markdown to HTML for the template
    for svc in services:
        svc["description_html"] = markdown.markdown(svc.get("description", ""))
    return templates.TemplateResponse("index.html", {"request": request, "services": services})

@app.get("/edit/{service_id}", response_class=HTMLResponse)
async def edit_service_get(request: Request, service_id: str):
    service = await get_repository().get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return templates.TemplateResponse("edit.html", {"request": request, "service": service})

@app.post("/edit/{service_id}")
async def edit_service_post(service_id: str, description: str = Form(...)):
    result = await get_repository().update_service_description(service_id, description)
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Service not found")
    return RedirectResponse(url="/", status_code=303)

@app.get("/api/status/{service_id}")
async def check_status(service_id: str):
    service = await get_repository().get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    is_up = False
    svc_type = service.get("type", "http")
    address = service.get("address", "")

    try:
        if svc_type == "http":
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(address)
                is_up = response.status_code < 400
        elif svc_type == "tcp":
            host, port = address.split(":")
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3.0)
            result = sock.connect_ex((host, int(port)))
            is_up = (result == 0)
            sock.close()
    except Exception:
        is_up = False

    return {"id": service_id, "status": "up" if is_up else "down"}
