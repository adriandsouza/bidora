from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SearchIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    semantic_query: str = Field(max_length=500)
    category: str | None = None
    min_price: Decimal | None = Field(default=None, ge=0, le=9999999999)
    max_price: Decimal | None = Field(default=None, ge=0, le=9999999999)
    listing_type: Literal["FIXED_PRICE", "AUCTION", "AUCTION_WITH_BUY_NOW"] | None = None
    sort: Literal["newest", "price_asc", "price_desc", "ending_soon"] | None = None

    @model_validator(mode="after")
    def price_range(self):
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("Invalid price range")
        return self
