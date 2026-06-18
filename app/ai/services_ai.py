from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ai.openai_client import get_openai_client


class AIServicesPreviewRequest(BaseModel):
    docker_ps_text: str = Field(min_length=1)
    server_target: str = Field(min_length=1)


class AIServiceCandidate(BaseModel):
    name: str = Field(min_length=1)
    type: Literal["http", "tcp"]
    address: str = Field(min_length=1)
    description: str = ""
    link: str = ""


class AIServicesPreviewResponse(BaseModel):
    services: list[AIServiceCandidate]


def _format_services_for_markdown(services):
    if not services:
        return "No existing services."

    lines = []
    for service in services:
        lines.append(
            f"- {service.get('name', '')} | {service.get('type', 'http')} | {service.get('address', '')} | {service.get('description', '')} | {service.get('link', '')}"
        )
    return "\n".join(lines)


async def preview_ai_services(existing_services, docker_ps_text: str, server_target: str) -> AIServicesPreviewResponse:
    client = get_openai_client()
    system_prompt = (
        "You create service definitions for a dashboard. "
        "Return JSON only with a top-level services array. "
        "Create only new services that are not already in the existing services list. "
        "Use the docker ps output as the source of truth for candidates. "
        "Use the provided server target as the base host for generated addresses. "
        "If the target includes a scheme, preserve it; otherwise treat it as a host or IP. "
        "Every returned service must have name, type, address, description, and link. "
        "type must be either http or tcp. "
        "Prefer http when the container exposes a URL; use tcp for raw ports. "
        "Set link to an empty string when no useful link exists. "
        "Example service: "
        '{"name":"example-service","type":"http","address":"https://example.com","description":"Example service description","link":"https://example.com"}. '
        "Return only valid JSON, with no markdown fences or extra commentary."
    )

    user_prompt = f"""# Existing Services
{_format_services_for_markdown(existing_services)}

# Server Target
Use these server targets when creating the adresses and links of the various services: '{server_target}', and remember:
- when choosing 'http' set address and link in a correct format, like http, https or '', the host, the optional port (do not provide like http://hostname:3000-3001 because it is not a right format)
- when choosing 'tcp' set address in a correct format, like hostname:port or IP:port, and link should be empty string

# Terminal Output with containers info:
```text
{docker_ps_text}
```

# Task
Create the full list of services that should be added to the dashboard, based on the terminal output with containers info (without existing services). Return only valid JSON with a top-level services array, and no extra commentary.
"""
    
    result = await client.responses.parse(
        model="gpt-5-nano",
        input=[
            {"role": "developer", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        reasoning={"effort": "minimal"},
        store=False,
        text_format=AIServicesPreviewResponse,
    )
    new_services = result.output_parsed
    if new_services is None:
        raise HTTPException(status_code=500, detail="Failed to parse AI response.")

    existing_names = {service.get("name", "").strip().lower() for service in existing_services}
    filtered_services = []
    for service in new_services.services:
        if service.name.strip().lower() in existing_names:
            continue
        filtered_services.append(service)

    return AIServicesPreviewResponse(services=filtered_services)
