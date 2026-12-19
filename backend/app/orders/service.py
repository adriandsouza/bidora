from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auctions.models import Auction
from app.auctions.rules import validate_open
from app.cart.models import Cart, CartItem
from app.catalogue.models import Product
from app.core.exceptions import Conflict
from app.orders.models import Order, OrderItem
from app.users.models import User


async def checkout(session: AsyncSession, user_id: int, key: str, fail: bool = False) -> int:
    async with session.begin():
        # User lock serializes cart creation and all operations for this buyer.
        await session.scalar(select(User).where(User.id == user_id).with_for_update())
        old = await session.scalar(
            select(Order).where(Order.user_id == user_id, Order.request_key == key)
        )
        if old:
            return old.id
        cart = await session.scalar(select(Cart).where(Cart.user_id == user_id))
        items = (
            (await session.scalars(select(CartItem).where(CartItem.cart_id == cart.id))).all()
            if cart
            else []
        )
        if not items:
            raise Conflict("Your cart is empty")
        ids = sorted(item.product_id for item in items)
        auctions = (
            await session.scalars(
                select(Auction)
                .where(Auction.product_id.in_(ids))
                .order_by(Auction.id)
                .with_for_update()
            )
        ).all()
        products = {
            p.id: p
            for p in (
                await session.scalars(
                    select(Product)
                    .where(Product.id.in_(ids))
                    .order_by(Product.id)
                    .with_for_update()
                )
            ).all()
        }
        by_product = {a.product_id: a for a in auctions}
        now = await session.scalar(select(func.clock_timestamp()))
        total = Decimal("0")
        for item in items:
            p = products[item.product_id]
            if p.stock < item.quantity:
                raise Conflict(f"Insufficient stock: {p.title}")
            if p.listing_type != "FIXED_PRICE":
                a = by_product.get(p.id)
                if p.listing_type != "AUCTION_WITH_BUY_NOW" or item.quantity != 1 or a is None:
                    raise Conflict("This listing cannot be purchased through the cart")
                validate_open(a.status, a.start_time, a.end_time, now)
                # Buy Now remains available until closure, even after bidding starts.
            total += p.price * item.quantity
        if fail:
            raise Conflict("Mock payment declined; no stock or order changes were made")
        order = Order(user_id=user_id, request_key=key, status="PAID", total=total)
        session.add(order)
        await session.flush()
        for item in items:
            p = products[item.product_id]
            p.stock -= item.quantity
            auction = by_product.get(p.id)
            if auction:
                auction.status = "SOLD"
                auction.revision += 1
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=p.id,
                    auction_id=auction.id if auction else None,
                    title=p.title,
                    quantity=item.quantity,
                    unit_price=p.price,
                )
            )
        await session.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        result = order.id
    return result


async def pay(session: AsyncSession, order_id: int, user_id: int, fail: bool) -> None:
    async with session.begin():
        order = await session.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user_id).with_for_update()
        )
        if order is None:
            raise Conflict("Order does not exist")
        if order.status == "PAID":
            return
        if fail:
            raise Conflict("Mock payment declined")
        order.status = "PAID"
