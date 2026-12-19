import asyncio
import json
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.auctions.models import Auction, Bid
from app.auctions.rules import minimum_bid
from app.auctions.service import place_bid
from app.core.database import Session
from app.core.security import current_user
from app.users.models import User

router = APIRouter(prefix="/api/auctions", tags=["Auctions"])


class BidInput(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


async def snapshot(auction_id: int) -> dict:
    async with Session() as session:
        auction = await session.get(Auction, auction_id)
        if auction is None:
            raise HTTPException(404, "Auction not found")
        now = await session.scalar(select(func.clock_timestamp()))
        history = (
            await session.execute(
                select(Bid, User.name)
                .join(User, Bid.user_id == User.id)
                .where(Bid.auction_id == auction_id)
                .order_by(Bid.id.desc())
                .limit(50)
            )
        ).all()
        return {
            "id": auction.id,
            "status": auction.status,
            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "server_time": now.isoformat(),
            "highest_bid": str(auction.highest_bid) if auction.highest_bid else None,
            "highest_bidder_id": auction.highest_bidder_id,
            "minimum_bid": str(
                minimum_bid(auction.starting_price, auction.highest_bid, auction.minimum_increment)
            ),
            "revision": auction.revision,
            "history": [
                {
                    "id": bid.id,
                    "amount": str(bid.amount),
                    "bidder": name[:1] + "***",
                    "created_at": bid.created_at.isoformat(),
                }
                for bid, name in history
            ],
        }


@router.get("/{auction_id}")
async def detail(auction_id: int):
    return await snapshot(auction_id)


@router.post("/{auction_id}/bids")
async def submit(
    auction_id: int,
    body: BidInput,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
    user: User = Depends(current_user),
):
    async with Session() as session:
        bid_id = await place_bid(session, auction_id, user.id, body.amount, idempotency_key)
    return {"bid_id": bid_id, "auction": await snapshot(auction_id)}


@router.get("/{auction_id}/events")
async def events(auction_id: int, request: Request):
    initial = await snapshot(auction_id)

    async def stream():
        state = initial
        revision = -1
        while not await request.is_disconnected():
            if state["revision"] != revision:
                revision = state["revision"]
                yield f"id: {revision}\nevent: state\ndata: {json.dumps(state)}\n\n"
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)
            # Every snapshot releases its connection before waiting. Reconnect always sends full state.
            state = await snapshot(auction_id)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/mine/bids")
async def mine(user: User = Depends(current_user)):
    from app.catalogue.models import Product

    async with Session() as session:
        rows = (
            await session.execute(
                select(Bid, Auction, Product)
                .join(Auction, Bid.auction_id == Auction.id)
                .join(Product, Auction.product_id == Product.id)
                .where(Bid.user_id == user.id)
                .order_by(Bid.id.desc())
            )
        ).all()
        seen = set()
        result = []
        for bid, auction, product in rows:
            if auction.id not in seen:
                result.append(
                    {
                        "product_id": product.id,
                        "title": product.title,
                        "amount": str(bid.amount),
                        "winning": auction.highest_bidder_id == user.id,
                        "status": auction.status,
                    }
                )
                seen.add(auction.id)
        return result
