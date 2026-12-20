import asyncio
import logging
import time

import httpx

from app.ai.providers.base import EmbeddingProvider, LanguageProvider
from app.core.config import settings

logger = logging.getLogger(__name__)


async def post(url: str, body: dict, headers: dict | None = None) -> dict:
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            for attempt in range(2):
                try:
                    response = await client.post(url, json=body, headers=headers)
                    response.raise_for_status()
                    return response.json()
                except (httpx.ConnectError, httpx.ReadTimeout):
                    if attempt:
                        raise
                    await asyncio.sleep(0.1)
    finally:
        logger.info("inference", extra={"latency_seconds": round(time.monotonic() - started, 3)})
    raise RuntimeError("Provider failed")


class OllamaProvider:
    @property
    def identity(self):
        return f"ollama:{settings.embedding_model}:{settings.embedding_dimensions}"

    async def generate(self, prompt: str, schema: dict) -> str:
        result = await post(
            f"{settings.ollama_base_url}/api/generate",
            {
                "model": settings.llm_model,
                "prompt": prompt,
                "format": schema,
                "stream": False,
                "options": {"temperature": 0},
            },
        )
        return result["response"]

    async def embed(self, text: str) -> list[float]:
        result = await post(
            f"{settings.ollama_base_url}/api/embed",
            {"model": settings.embedding_model, "input": text},
        )
        return result["embeddings"][0]


class HostedProvider:
    @property
    def identity(self):
        return f"{settings.hosted_base_url}:{settings.hosted_embedding_model}:{settings.embedding_dimensions}"

    @property
    def headers(self):
        return {"Authorization": f"Bearer {settings.hosted_api_key}"}

    async def generate(self, prompt: str, schema: dict) -> str:
        result = await post(
            f"{settings.hosted_base_url}/chat/completions",
            {
                "model": settings.hosted_llm_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "search", "schema": schema},
                },
            },
            self.headers,
        )
        return result["choices"][0]["message"]["content"]

    async def embed(self, text: str) -> list[float]:
        result = await post(
            f"{settings.hosted_base_url}/embeddings",
            {
                "model": settings.hosted_embedding_model,
                "input": text,
                "dimensions": settings.embedding_dimensions,
            },
            self.headers,
        )
        return result["data"][0]["embedding"]


def language() -> LanguageProvider:
    return HostedProvider() if settings.ai_provider == "hosted" else OllamaProvider()


def embeddings() -> EmbeddingProvider:
    return HostedProvider() if settings.embedding_provider == "hosted" else OllamaProvider()
