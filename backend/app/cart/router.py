from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.cart.models import Cart, CartItem
from app.catalogue.models import Product
from app.core.database import Session
from app.core.exceptions import Conflict
from app.core.security import current_user
from app.users.models import User

router = APIRouter(prefix="/api/cart", tags=["Cart"])


class Quantity(BaseModel):
    quantity: int = Field(ge=1, le=99)


@router.get("")
async def get_cart(user: User = Depends(current_user)):
    async with Session() as session:
        rows = (
            await session.execute(
                select(CartItem, Product)
                .join(Cart, CartItem.cart_id == Cart.id)
                .join(Product, CartItem.product_id == Product.id)
                .where(Cart.user_id == user.id)
            )
        ).all()
        return {
            "items": [
                {
                    "product_id": p.id,
                    "title": p.title,
                    "price": str(p.price),
                    "quantity": i.quantity,
                    "listing_type": p.listing_type,
                    "stock": p.stock,
                }
                for i, p in rows
            ],
            "total": str(sum(p.price * i.quantity for i, p in rows)),
        }


@router.put("/{product_id}")
async def update(product_id: int, body: Quantity, user: User = Depends(current_user)):
    async with Session.begin() as session:
        await session.scalar(select(User).where(User.id == user.id).with_for_update())
        p = await session.get(Product, product_id)
        if p is None or p.listing_type == "AUCTION" or p.stock < body.quantity:
            raise Conflict("Product cannot be added with this quantity")
        if p.listing_type != "FIXED_PRICE" and body.quantity != 1:
            raise Conflict("An auction is a single sellable unit")
        cart = await session.scalar(select(Cart).where(Cart.user_id == user.id))
        if cart is None:
            cart = Cart(user_id=user.id)
            session.add(cart)
            await session.flush()
        item = await session.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
        )
        if item:
            item.quantity = body.quantity
        else:
            session.add(CartItem(cart_id=cart.id, product_id=product_id, quantity=body.quantity))
    return {"ok": True}


@router.delete("/{product_id}")
async def remove(product_id: int, user: User = Depends(current_user)):
    async with Session.begin() as session:
        await session.scalar(select(User).where(User.id == user.id).with_for_update())
        cart = await session.scalar(select(Cart).where(Cart.user_id == user.id))
        if cart:
            await session.execute(
                delete(CartItem).where(
                    CartItem.cart_id == cart.id, CartItem.product_id == product_id
                )
            )
    return {"ok": True}
