import os

from fastapi import HTTPException
from openai import AsyncOpenAI


def get_openai_client() -> AsyncOpenAI:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY is missing.")

    return AsyncOpenAI(api_key=api_key)
