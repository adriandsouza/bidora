from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Auction(Base):
    __tablename__ = "auctions"
    __table_args__ = (
        CheckConstraint("end_time > start_time"),
        CheckConstraint("starting_price > 0"),
        CheckConstraint("minimum_increment > 0"),
        CheckConstraint("reserve_price IS NULL OR reserve_price >= starting_price"),
        CheckConstraint("highest_bid IS NULL OR highest_bid >= starting_price"),
        CheckConstraint("(highest_bid IS NULL) = (highest_bidder_id IS NULL)"),
        CheckConstraint("status IN ('OPEN','SOLD','NO_SALE')"),
        Index(
            "ix_auctions_open_deadline",
            "end_time",
            postgresql_where=__import__("sqlalchemy").text("status = 'OPEN'"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), unique=True)
    status: Mapped[str] = mapped_column(String(12), default="OPEN")
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    starting_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    minimum_increment: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reserve_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    highest_bid: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    highest_bidder_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    revision: Mapped[int] = mapped_column(default=0)


class Bid(Base):
    __tablename__ = "bids"
    __table_args__ = (
        UniqueConstraint("auction_id", "amount"),
        UniqueConstraint("auction_id", "user_id", "request_key"),
        CheckConstraint("amount > 0"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    auction_id: Mapped[int] = mapped_column(ForeignKey("auctions.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    request_key: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
