# Register every mapped table before configuring relationships or foreign keys.
import pytest_asyncio

import app.ai.embeddings.models  # noqa: F401
import app.auctions.models  # noqa: F401
import app.cart.models  # noqa: F401
import app.catalogue.models  # noqa: F401
import app.orders.models  # noqa: F401
import app.users.models  # noqa: F401
from app.core.database import engine


@pytest_asyncio.fixture(autouse=True)
async def dispose_connections():
    yield
    await engine.dispose()
