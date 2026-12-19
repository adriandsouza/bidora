"""Run only against an isolated migrated PostgreSQL database, never production."""

import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.auctions.models import Auction, Bid
from app.auctions.service import place_bid
from app.catalogue.models import Category, Product
from app.core.database import Session
from app.core.exceptions import Conflict
from app.users.models import User


@pytest.mark.asyncio
async def test_twenty_identical_bids_accept_exactly_one():
    suffix = uuid4().hex
    async with Session.begin() as session:
        now = await session.scalar(select(func.clock_timestamp()))
        user = User(
            email=f"{suffix}@example.test",
            name="Concurrency buyer",
            password_hash="not-used-in-service-test",
            role="BUYER",
        )
        category = Category(name=suffix)
        session.add_all([user, category])
        await session.flush()
        product = Product(
            category_id=category.id,
            title="Concurrency fixture",
            description="Isolated test auction",
            price=Decimal("100"),
            stock=1,
            listing_type="AUCTION",
        )
        session.add(product)
        await session.flush()
        auction = Auction(
            product_id=product.id,
            start_time=now - timedelta(minutes=1),
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("100"),
            minimum_increment=Decimal("10"),
        )
        session.add(auction)
        await session.flush()
        auction_id, user_id = auction.id, user.id
    gate = asyncio.Event()

    async def attempt(number):
        async with Session() as independent_session:
            await gate.wait()
            try:
                return await place_bid(
                    independent_session, auction_id, user_id, Decimal("100"), f"request-{number:08}"
                )
            except Conflict:
                return None

    tasks = [asyncio.create_task(attempt(i)) for i in range(20)]
    gate.set()
    results = await asyncio.gather(*tasks)
    assert sum(result is not None for result in results) == 1
    async with Session() as session:
        assert (
            await session.scalar(
                select(func.count()).select_from(Bid).where(Bid.auction_id == auction_id)
            )
            == 1
        )
        persisted = await session.get(Auction, auction_id)
        assert persisted.highest_bid == Decimal("100")
        assert persisted.highest_bidder_id == user_id
        assert persisted.revision == 1
