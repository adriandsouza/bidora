import asyncio
import logging

from app.auctions.service import close_expired
from app.core.database import Session


async def run():
    while True:
        try:
            async with Session() as session:
                await close_expired(session)
        except Exception:
            logging.exception("auction_closure_failed")
        await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(run())
