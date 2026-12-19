from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auctions.models import Auction, Bid
from app.auctions.rules import extended_deadline, minimum_bid, validate_open
from app.catalogue.models import Product
from app.core.exceptions import Conflict
from app.orders.models import Order, OrderItem
from app.users.models import User


async def place_bid(
    session: AsyncSession, auction_id: int, user_id: int, amount: Decimal, key: str
) -> int:
    async with session.begin():
        auction = await session.scalar(
            select(Auction).where(Auction.id == auction_id).with_for_update()
        )
        if auction is None:
            raise Conflict("Auction does not exist")
        # The lock serializes bids, closure and Buy Now. Database time must be read AFTER it.
        now = await session.scalar(select(func.clock_timestamp()))
        previous = await session.scalar(
            select(Bid).where(
                Bid.auction_id == auction_id, Bid.user_id == user_id, Bid.request_key == key
            )
        )
        if previous:
            if previous.amount != amount:
                raise Conflict("Idempotency key was used with a different amount")
            return previous.id
        user = await session.get(User, user_id)
        if user is None or user.role != "BUYER":
            raise Conflict("Only buyers may bid")
        validate_open(auction.status, auction.start_time, auction.end_time, now)
        minimum = minimum_bid(
            auction.starting_price, auction.highest_bid, auction.minimum_increment
        )
        if amount < minimum:
            raise Conflict(
                "Bid is below the minimum",
                highest_bid=str(auction.highest_bid) if auction.highest_bid else None,
                minimum_valid_amount=str(minimum),
            )
        bid = Bid(auction_id=auction_id, user_id=user_id, amount=amount, request_key=key)
        session.add(bid)
        auction.highest_bid = amount
        auction.highest_bidder_id = user_id
        auction.end_time = extended_deadline(auction.end_time, now)
        auction.revision += 1
        await session.flush()
        bid_id = bid.id
    return bid_id


async def close_expired(session: AsyncSession) -> int:
    count = 0
    async with session.begin():
        auctions = (
            await session.scalars(
                select(Auction)
                .where(Auction.status == "OPEN", Auction.end_time <= func.clock_timestamp())
                .order_by(Auction.id)
                .limit(50)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for auction in auctions:
            now = await session.scalar(select(func.clock_timestamp()))
            if auction.status != "OPEN" or auction.end_time > now:
                continue
            sold = auction.highest_bid is not None and (
                auction.reserve_price is None or auction.highest_bid >= auction.reserve_price
            )
            auction.status = "SOLD" if sold else "NO_SALE"
            auction.revision += 1
            if sold:
                product = await session.scalar(
                    select(Product).where(Product.id == auction.product_id).with_for_update()
                )
                product.stock = 0
                order = Order(
                    user_id=auction.highest_bidder_id,
                    auction_id=auction.id,
                    request_key=f"winner:{auction.id}",
                    status="PENDING_PAYMENT",
                    total=auction.highest_bid,
                )
                session.add(order)
                await session.flush()
                session.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        auction_id=auction.id,
                        title=product.title,
                        quantity=1,
                        unit_price=auction.highest_bid,
                    )
                )
            count += 1
    return count
