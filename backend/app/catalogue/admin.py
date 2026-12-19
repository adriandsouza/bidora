from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import delete, func, select

from app.ai.embeddings.models import ProductEmbedding
from app.auctions.models import Auction, Bid
from app.catalogue.models import Category, Product, ProductImage
from app.core.database import Session
from app.core.exceptions import Conflict
from app.core.security import admin

router = APIRouter(prefix="/api/admin", tags=["Administration"], dependencies=[Depends(admin)])


class ProductInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=10000)
    category_id: int
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    stock: int = Field(ge=0, le=100000)
    listing_type: Literal["FIXED_PRICE", "AUCTION", "AUCTION_WITH_BUY_NOW"]
    specifications: dict[str, str] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list, max_length=30)
    image: str = Field(pattern=r"^/images/[a-zA-Z0-9_-]+\.(jpg|webp|png)$")
    start_time: AwareDatetime | None = None
    end_time: AwareDatetime | None = None
    starting_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    minimum_increment: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    reserve_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def auction_rules(self):
        if self.listing_type != "FIXED_PRICE":
            if (
                not all(
                    [self.start_time, self.end_time, self.starting_price, self.minimum_increment]
                )
                or self.stock != 1
            ):
                raise ValueError("Auctions require one unit, dates, starting price and increment")
            if self.end_time <= self.start_time:
                raise ValueError("End must follow start")
            if self.reserve_price and self.reserve_price < self.starting_price:
                raise ValueError("Reserve must be at least the starting price")
        return self


@router.get("/products")
async def list_products():
    async with Session() as session:
        rows = (
            await session.execute(
                select(Product, Auction)
                .outerjoin(Auction, Auction.product_id == Product.id)
                .order_by(Product.id)
            )
        ).all()
        return [
            {
                "id": p.id,
                "title": p.title,
                "listing_type": p.listing_type,
                "stock": p.stock,
                "price": str(p.price),
                "auction_id": a.id if a else None,
            }
            for p, a in rows
        ]


async def save(body: ProductInput, product_id: int | None):
    async with Session.begin() as session:
        auction = (
            await session.scalar(
                select(Auction).where(Auction.product_id == product_id).with_for_update()
            )
            if product_id
            else None
        )
        product = (
            await session.scalar(select(Product).where(Product.id == product_id).with_for_update())
            if product_id
            else None
        )
        if product_id and product is None:
            raise HTTPException(404, "Product not found")
        if auction and (
            auction.status != "OPEN"
            or await session.scalar(
                select(func.count()).select_from(Bid).where(Bid.auction_id == auction.id)
            )
        ):
            raise Conflict("Auction listings cannot be edited after bidding or closure")
        if product and product.listing_type != body.listing_type:
            raise Conflict("Listing type cannot be changed after creation")
        if await session.get(Category, body.category_id) is None:
            raise Conflict("Unknown category")
        fields = body.model_dump(
            include={
                "title",
                "description",
                "category_id",
                "price",
                "stock",
                "listing_type",
                "specifications",
                "tags",
            }
        )
        if product is None:
            product = Product(**fields)
            session.add(product)
            await session.flush()
        else:
            for key, value in fields.items():
                setattr(product, key, value)
        if body.listing_type != "FIXED_PRICE":
            rules = body.model_dump(
                include={
                    "start_time",
                    "end_time",
                    "starting_price",
                    "minimum_increment",
                    "reserve_price",
                }
            )
            if auction:
                for key, value in rules.items():
                    setattr(auction, key, value)
                auction.revision += 1
            else:
                session.add(Auction(product_id=product.id, **rules))
        await session.execute(delete(ProductImage).where(ProductImage.product_id == product.id))
        session.add(
            ProductImage(product_id=product.id, path=body.image, alt=body.title, position=0)
        )
        await session.execute(
            delete(ProductEmbedding).where(ProductEmbedding.product_id == product.id)
        )
        return {"id": product.id}


@router.post("/products", status_code=201)
async def create(body: ProductInput):
    return await save(body, None)


@router.put("/products/{product_id}")
async def edit(product_id: int, body: ProductInput):
    return await save(body, product_id)


@router.get("/products/{product_id}")
async def editable(product_id: int):
    async with Session() as session:
        p = await session.get(Product, product_id)
        if p is None:
            raise HTTPException(404, "Product not found")
        a = await session.scalar(select(Auction).where(Auction.product_id == product_id))
        image = await session.scalar(
            select(ProductImage).where(ProductImage.product_id == product_id)
        )
        data = {
            key: getattr(p, key)
            for key in [
                "title",
                "description",
                "category_id",
                "price",
                "stock",
                "listing_type",
                "specifications",
                "tags",
            ]
        }
        data["image"] = image.path if image else "/images/furniture.jpg"
        if a:
            data.update(
                {
                    key: getattr(a, key)
                    for key in [
                        "start_time",
                        "end_time",
                        "starting_price",
                        "minimum_increment",
                        "reserve_price",
                    ]
                }
            )
        return data
