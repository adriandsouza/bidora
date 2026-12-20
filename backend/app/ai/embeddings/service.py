import hashlib
import json
import math

from sqlalchemy import select

from app.ai.embeddings.models import ProductEmbedding
from app.ai.providers.clients import embeddings
from app.catalogue.models import Category, Product
from app.core.config import settings
from app.core.database import Session


def valid_vector(vector: list[float]) -> list[float]:
    if (
        len(vector) != settings.embedding_dimensions
        or not all(math.isfinite(x) for x in vector)
        or not any(vector)
    ):
        raise ValueError("Invalid embedding vector dimensions or values")
    return vector


async def backfill() -> int:
    provider = embeddings()
    count = 0
    async with Session() as session:
        rows = (await session.execute(select(Product, Category.name).join(Category))).all()
    for p, category in rows:
        source = json.dumps(
            [p.title, p.description, category, p.specifications, p.tags], sort_keys=True
        )
        fingerprint = hashlib.sha256(source.encode()).hexdigest()
        async with Session() as session:
            old = await session.get(ProductEmbedding, p.id)
            if old and old.model == provider.identity and old.fingerprint == fingerprint:
                continue
        vector = valid_vector(await provider.embed(source))
        async with Session.begin() as session:
            # Recheck the source under a product lock so a concurrent edit cannot publish stale data.
            current = await session.scalar(
                select(Product).where(Product.id == p.id).with_for_update()
            )
            latest = json.dumps(
                [
                    current.title,
                    current.description,
                    category,
                    current.specifications,
                    current.tags,
                ],
                sort_keys=True,
            )
            if latest != source or current.category_id != p.category_id:
                continue
            await session.merge(
                ProductEmbedding(
                    product_id=p.id, model=provider.identity, fingerprint=fingerprint, vector=vector
                )
            )
        count += 1
    return count
