import httpx
from fastapi import APIRouter
from sqlalchemy import func, select

from app.ai.embeddings.models import ProductEmbedding
from app.ai.providers.clients import embeddings
from app.core.config import settings
from app.core.database import Session

router = APIRouter(prefix="/api/ai", tags=["AI readiness"])


@router.get("/status")
async def status():
    ready = False
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{settings.ollama_base_url}/api/tags")
            response.raise_for_status()
            models = [item["name"] for item in response.json()["models"]]
            ready = any(
                m == settings.llm_model or m == settings.llm_model + ":latest" for m in models
            )
    except (httpx.HTTPError, ValueError, KeyError):
        models = []
    async with Session() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(ProductEmbedding)
            .where(ProductEmbedding.model == embeddings().identity)
        )
    return {
        "language_provider": settings.ai_provider,
        "local_model_ready": ready,
        "embedding_provider": settings.embedding_provider,
        "embedded_products": count,
        "fallback_available": True,
    }
