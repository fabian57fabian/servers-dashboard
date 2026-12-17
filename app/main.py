import asyncio
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler as default_http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from config import load_settings, validate_bootstrap_password
from dependencies.auth import hash_password
from dependencies.csrf import CSRF_FAILED_DETAIL, verify_csrf
from mcp_server import build_mcp_app
from repositories.login_attempts_repository import LoginAttemptsRepository
from repositories.mcp_keys_repository import McpKeysRepository
from repositories.services_repository import ServicesRepository
from repositories.sessions_repository import SessionsRepository
from repositories.users_repository import UsersRepository
from routers.admin import admin_router
from routers.auth import auth_router
from routers.services import services_router
from security_headers import SecurityHeadersMiddleware
from state import (
    set_login_attempts_repository,
    set_mcp_keys_repository,
    set_services_repository,
    set_sessions_repository,
    set_users_repository,
)

load_dotenv()  # Load environment variables from .env file

settings = load_settings()  # Fails fast when SECRET_KEY is missing or weak
mcp_app = build_mcp_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await startup_event()
    try:
        async with mcp_app.lifespan(mcp_app):
            yield
    finally:
        await shutdown_event()


app = FastAPI(title="Services Dashboard", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

MONGODB_URI = os.getenv("MONGODB_URI", None)
MONGODB_DB = os.getenv("MONGODB_DB", None)
INITIAL_ADMIN_USERNAME = os.getenv("INITIAL_ADMIN_USERNAME", "admin")
INITIAL_ADMIN_PASSWORD = os.getenv("INITIAL_ADMIN_PASSWORD")
INITIAL_ADMIN_ROLE = os.getenv("INITIAL_ADMIN_ROLE", "admin")

repository: ServicesRepository | None = None
users_repository: UsersRepository | None = None
mcp_keys_repository: McpKeysRepository | None = None
sessions_repository: SessionsRepository | None = None
login_attempts_repository: LoginAttemptsRepository | None = None

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="servers_dashboard_session",
    max_age=settings.session_max_age,
    same_site="lax",
    https_only=settings.cookie_secure,
)
# Added last so it wraps every response, including session cookie handling
app.add_middleware(SecurityHeadersMiddleware, hsts=settings.cookie_secure)

csrf_protection = [Depends(verify_csrf)]
app.include_router(auth_router, dependencies=csrf_protection)
app.include_router(services_router, dependencies=csrf_protection)
app.include_router(admin_router, dependencies=csrf_protection)
# Mounted last so the dashboard routes take precedence; MCP is served at /mcp (Bearer auth, no CSRF)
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

    if exc.status_code == 403 and exc.detail == CSRF_FAILED_DETAIL:
        return await default_http_exception_handler(request, exc)

    if exc.status_code == 403 and not request.url.path.startswith("/api/"):
        return RedirectResponse(url="/", status_code=303)

    return await default_http_exception_handler(request, exc)

async def startup_event():
    global repository, users_repository, mcp_keys_repository, sessions_repository, login_attempts_repository
    repository = ServicesRepository(MONGODB_URI, MONGODB_DB)
    users_repository = UsersRepository(MONGODB_URI, MONGODB_DB)
    mcp_keys_repository = McpKeysRepository(MONGODB_URI, MONGODB_DB)
    sessions_repository = SessionsRepository(
        MONGODB_URI, MONGODB_DB, settings.session_max_age, settings.session_idle_timeout
    )
    login_attempts_repository = LoginAttemptsRepository(MONGODB_URI, MONGODB_DB)
    await repository.initialize()
    await users_repository.initialize()
    await mcp_keys_repository.initialize()
    await sessions_repository.initialize()
    await login_attempts_repository.initialize()
    set_services_repository(repository)
    set_users_repository(users_repository)
    set_mcp_keys_repository(mcp_keys_repository)
    set_sessions_repository(sessions_repository)
    set_login_attempts_repository(login_attempts_repository)

    if await users_repository.collection.count_documents({}) == 0:
        initial_password = validate_bootstrap_password(INITIAL_ADMIN_PASSWORD)
        await users_repository.seed_initial_admin(
            INITIAL_ADMIN_USERNAME,
            await asyncio.to_thread(hash_password, initial_password),
            role=INITIAL_ADMIN_ROLE,
        )

async def shutdown_event():
    if repository is not None:
        repository.close()
    if users_repository is not None:
        users_repository.close()
    if mcp_keys_repository is not None:
        mcp_keys_repository.close()
    if sessions_repository is not None:
        sessions_repository.close()
    if login_attempts_repository is not None:
        login_attempts_repository.close()
