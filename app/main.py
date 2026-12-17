import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler as default_http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from dependencies.auth import hash_password
from mcp_server import build_mcp_app
from repositories.services_repository import ServicesRepository
from repositories.users_repository import UsersRepository
from routers.admin import admin_router
from routers.auth import auth_router
from routers.services import services_router
from state import set_services_repository, set_users_repository

load_dotenv()  # Load environment variables from .env file

mcp_app = build_mcp_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await startup_event()
    try:
        if mcp_app is None:
            yield
        else:
            async with mcp_app.lifespan(mcp_app):
                yield
    finally:
        await shutdown_event()


app = FastAPI(title="Services Dashboard", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

MONGODB_URI = os.getenv("MONGODB_URI", None)
MONGODB_DB = os.getenv("MONGODB_DB", None)
SESSION_SECRET_KEY = os.getenv("SESSION_SECRET_KEY", "dev-session-secret-change-me")
INITIAL_ADMIN_USERNAME = os.getenv("INITIAL_ADMIN_USERNAME", "admin")
INITIAL_ADMIN_PASSWORD = os.getenv("INITIAL_ADMIN_PASSWORD", "admin123")
INITIAL_ADMIN_ROLE = os.getenv("INITIAL_ADMIN_ROLE", "admin")

repository: ServicesRepository | None = None
users_repository: UsersRepository | None = None

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET_KEY,
    session_cookie="servers_dashboard_session",
    same_site="lax",
    https_only=False,
)

app.include_router(auth_router)
app.include_router(services_router)
app.include_router(admin_router)
if mcp_app is not None:
    # Mounted last so the dashboard routes take precedence; MCP is served at /mcp
    app.mount("/", mcp_app)


def get_repository():
    if repository is None:
        raise RuntimeError("Mongo repository has not been initialized")
    return repository


def get_users_repo():
    if users_repository is None:
        raise RuntimeError("Users repository has not been initialized")
    return users_repository


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code == 401 and not request.url.path.startswith("/api/"):
        return RedirectResponse(url="/login", status_code=303)

    if exc.status_code == 403 and not request.url.path.startswith("/api/"):
        return RedirectResponse(url="/", status_code=303)

    return await default_http_exception_handler(request, exc)

async def startup_event():
    global repository, users_repository
    repository = ServicesRepository(MONGODB_URI, MONGODB_DB)
    users_repository = UsersRepository(MONGODB_URI, MONGODB_DB)
    await repository.initialize()
    await users_repository.initialize()
    set_services_repository(repository)
    set_users_repository(users_repository)

    if await users_repository.collection.count_documents({}) == 0:
        await users_repository.seed_initial_admin(
            INITIAL_ADMIN_USERNAME,
            hash_password(INITIAL_ADMIN_PASSWORD),
            role=INITIAL_ADMIN_ROLE,
        )

async def shutdown_event():
    if repository is not None:
        repository.close()
    if users_repository is not None:
        users_repository.close()
