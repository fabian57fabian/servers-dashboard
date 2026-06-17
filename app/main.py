import asyncio
import json
import os
import socket

import httpx
import markdown
from motor.motor_asyncio import AsyncIOMotorClient
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

app = FastAPI(title="Service Dashboard")
templates = Jinja2Templates(directory="templates")

MONGODB_URI = os.getenv("MONGODB_URI", None)
MONGODB_DB = os.getenv("MONGODB_DB", None)
if MONGODB_URI is None or MONGODB_DB is None:
    raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")
MONGODB_COLLECTION = "services"
BASE_DIR = os.path.dirname(__file__)
mongo_client = AsyncIOMotorClient(MONGODB_URI)
services_collection = mongo_client[MONGODB_DB][MONGODB_COLLECTION]
migrations_collection = mongo_client[MONGODB_DB]["migrations"]
LEGACY_MIGRATION_ID = "legacy_services_json_migrated"

# Default data if the collection is empty on first boot
DEFAULT_SERVICES = [
    {
        "id": "1",
        "name": "Main Website",
        "type": "http",
        "address": "https://example.com",
        "description": "This is the **main website** serving the frontend.",
        "link": "https://example.com"
    },
    {
        "id": "2",
        "name": "PostgreSQL Database",
        "type": "tcp",
        "address": "127.0.0.1:5432",
        "description": "Main DB for user records.\n\n*   Port: 5432\n*   Env: Production",
        "link": ""
    }
]

def _clean_service(doc):
    return {
        "id": doc["id"],
        "name": doc.get("name", ""),
        "type": doc.get("type", "http"),
        "address": doc.get("address", ""),
        "description": doc.get("description", ""),
        "link": doc.get("link", ""),
    }

async def ensure_default_services():
    if await services_collection.count_documents({}) == 0:
        await services_collection.insert_many(DEFAULT_SERVICES)

async def wait_for_mongo(timeout_seconds=30):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_seconds
    while True:
        try:
            await mongo_client.admin.command("ping")
            return
        except Exception:
            if loop.time() >= deadline:
                raise
            await asyncio.sleep(1)

async def load_services():
    services = []
    async for doc in services_collection.find().sort("id", 1):
        services.append(_clean_service(doc))
    return services

async def save_services(services):
    await services_collection.delete_many({})
    if services:
        await services_collection.insert_many([_clean_service(service) for service in services])

async def get_service(service_id):
    doc = await services_collection.find_one({"id": service_id})
    return _clean_service(doc) if doc else None

@app.on_event("startup")
async def startup_event():
    await wait_for_mongo()
    await services_collection.create_index("id", unique=True)
    await ensure_default_services()

@app.on_event("shutdown")
async def shutdown_event():
    mongo_client.close()

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    services = await load_services()
    # Pre-render markdown to HTML for the template
    for svc in services:
        svc["description_html"] = markdown.markdown(svc.get("description", ""))
    return templates.TemplateResponse("index.html", {"request": request, "services": services})

@app.get("/edit/{service_id}", response_class=HTMLResponse)
async def edit_service_get(request: Request, service_id: str):
    service = await get_service(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return templates.TemplateResponse("edit.html", {"request": request, "service": service})

@app.post("/edit/{service_id}")
async def edit_service_post(service_id: str, description: str = Form(...)):
    result = await services_collection.update_one(
        {"id": service_id},
        {"$set": {"description": description}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Service not found")
    return RedirectResponse(url="/", status_code=303)

@app.get("/api/status/{service_id}")
async def check_status(service_id: str):
    service = await get_service(service_id)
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
