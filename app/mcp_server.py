from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from state import get_mcp_keys_repository, get_services_repository

MCP_PATH = "/mcp"


class ApiKeyVerifier(TokenVerifier):
    """Accepts API keys managed from the admin console, sent as `Authorization: Bearer <key>`."""

    async def verify_token(self, token: str) -> AccessToken | None:
        key = await get_mcp_keys_repository().verify_key(token)
        if key is None:
            return None
        return AccessToken(token=token, client_id=f"mcp-key:{key['id']}", scopes=[])


class NewService(BaseModel):
    name: str = Field(description="Unique service name")
    type: Literal["http", "tcp"] = Field(
        default="http", description="Check type: 'http' (full URL) or 'tcp' (HOST:PORT)"
    )
    address: str = Field(description="URL for http services, HOST:PORT for tcp services")
    description: str = Field(default="", description="Markdown description")
    link: str = Field(default="", description="Optional link opened from the dashboard")
    tags: list[str] = Field(default_factory=list, description="Optional tags")


def _validate_address(service_type: str, address: str) -> None:
    if service_type != "tcp":
        return
    host, sep, port = address.strip().rpartition(":")
    if not sep or not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise ValueError("TCP address must be in HOST:PORT format")


def _clean_tags(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tag.strip() for tag in tags if tag and tag.strip()))


def build_mcp() -> FastMCP:
    mcp = FastMCP("Servers Dashboard", auth=ApiKeyVerifier())

    @mcp.tool
    async def list_services(tag: str | None = None) -> list[dict]:
        """List all services registered in the dashboard, optionally filtered by tag."""
        services = await get_services_repository().load_services()
        if tag:
            services = [service for service in services if tag in service.get("tags", [])]
        return services

    @mcp.tool
    async def add_services(services: list[NewService]) -> dict:
        """Add a list of new services. Each service is created independently:
        the result lists the created services and the per-service errors
        (e.g. duplicate name, invalid address)."""
        repository = get_services_repository()
        created: list[dict] = []
        errors: list[dict] = []
        for service in services:
            try:
                _validate_address(service.type, service.address)
                created.append(
                    await repository.create_service(
                        service.name,
                        service.type,
                        service.address,
                        service.description,
                        service.link,
                        _clean_tags(service.tags),
                    )
                )
            except ValueError as exc:
                errors.append({"name": service.name, "error": str(exc)})
            except DuplicateKeyError:
                errors.append({"name": service.name, "error": "Service name already exists"})
        return {"created": created, "errors": errors}

    @mcp.tool
    async def edit_service(
        service_id: str,
        name: str | None = None,
        type: Literal["http", "tcp"] | None = None,
        address: str | None = None,
        description: str | None = None,
        link: str | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        """Edit one service identified by its id (see list_services).
        Only the provided fields are changed; `tags`, if provided, replaces all existing tags."""
        repository = get_services_repository()
        current = await repository.get_service(service_id)
        if current is None:
            raise ToolError(f"Service '{service_id}' not found")

        updated = {
            "name": current["name"] if name is None else name,
            "type": current["type"] if type is None else type,
            "address": current["address"] if address is None else address,
            "description": current["description"] if description is None else description,
            "link": current["link"] if link is None else link,
            "tags": current["tags"] if tags is None else _clean_tags(tags),
        }
        try:
            _validate_address(updated["type"], updated["address"])
            await repository.update_service(
                service_id,
                updated["name"],
                updated["type"],
                updated["address"],
                updated["description"],
                updated["link"],
                updated["tags"],
            )
        except ValueError as exc:
            raise ToolError(str(exc)) from exc
        except DuplicateKeyError as exc:
            raise ToolError("Service name already exists") from exc
        return await repository.get_service(service_id)

    return mcp


def build_mcp_app():
    """Return the ASGI app serving MCP at /mcp; access requires a key created in the admin console."""
    return build_mcp().http_app(path=MCP_PATH)
