from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.core.database import Session
from app.core.security import current_user
from app.orders.models import Order, OrderItem
from app.orders.service import checkout, pay
from app.users.models import User

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class Payment(BaseModel):
    fail: bool = False


@router.post("/checkout")
async def purchase(
    body: Payment,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
    user: User = Depends(current_user),
):
    async with Session() as session:
        return {"order_id": await checkout(session, user.id, idempotency_key, body.fail)}


@router.get("")
async def orders(user: User = Depends(current_user)):
    async with Session() as session:
        rows = (
            await session.execute(
                select(Order, OrderItem.title)
                .outerjoin(
                    OrderItem,
                    (OrderItem.order_id == Order.id) & (OrderItem.auction_id == Order.auction_id),
                )
                .where(Order.user_id == user.id)
                .order_by(Order.id.desc())
            )
        ).all()
        return [
            {
                "id": o.id,
                "total": str(o.total),
                "status": o.status,
                "auction_id": o.auction_id,
                "created_at": o.created_at,
                "title": title,
            }
            for o, title in rows
        ]


@router.get("/{order_id}")
async def detail(order_id: int, user: User = Depends(current_user)):
    async with Session() as session:
        o = await session.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user.id)
        )
        if o is None:
            raise HTTPException(404, "Order not found")
        items = (await session.scalars(select(OrderItem).where(OrderItem.order_id == o.id))).all()
        return {
            "id": o.id,
            "total": str(o.total),
            "status": o.status,
            "created_at": o.created_at,
            "items": [
                {
                    "title": i.title,
                    "quantity": i.quantity,
                    "unit_price": str(i.unit_price),
                    "line_total": str(i.unit_price * i.quantity),
                    "product_id": i.product_id,
                }
                for i in items
            ],
        }


@router.post("/{order_id}/pay")
async def payment(order_id: int, body: Payment, user: User = Depends(current_user)):
    async with Session() as session:
        await pay(session, order_id, user.id, body.fail)
    return {"ok": True}
