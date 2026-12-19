import asyncio
import logging

from app.ai.embeddings.service import backfill


async def run():
    while True:
        try:
            await backfill()
        except Exception as error:
            logging.getLogger(__name__).warning(
                "embedding_backfill_unavailable: %s", type(error).__name__
            )
        await asyncio.sleep(30)


if __name__ == "__main__":
    asyncio.run(run())
