from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ai.openai_client import get_openai_client


class AIServicesPreviewRequest(BaseModel):
    docker_ps_text: str = Field(min_length=1)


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


async def preview_ai_services(existing_services, docker_ps_text: str) -> AIServicesPreviewResponse:
    client = get_openai_client()
    system_prompt = (
        "You create service definitions for a dashboard. "
        "Return JSON only with a top-level services array. "
        "Create only new services that are not already in the existing services list. "
        "Use the docker ps output as the source of truth for candidates. "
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

# Docker Ps Output
```text
{docker_ps_text}
```

# Task
Create the smallest useful list of new services that should be added.

# Output Requirements
Return JSON only with a top-level `services` array.
Each service must include `name`, `type`, `address`, `description`, and `link`.
"""

    response = await client.responses.create(
        model="gpt-5-nano",
        instructions=system_prompt,
        input=user_prompt,
    )

    try:
        content = response.output_text or ""
    except AttributeError:
        content = ""

    if not content:
        raise HTTPException(status_code=502, detail="OpenAI returned an invalid response.")

    try:
        import json

        parsed = json.loads(content)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="OpenAI returned non-JSON content.")

    try:
        preview = AIServicesPreviewResponse(**parsed)
    except Exception:
        raise HTTPException(status_code=502, detail="OpenAI returned an invalid service list.")

    existing_names = {service.get("name", "").strip().lower() for service in existing_services}
    filtered_services = []
    for service in preview.services:
        if service.name.strip().lower() in existing_names:
            continue
        filtered_services.append(service)

    return AIServicesPreviewResponse(services=filtered_services)
