from datetime import datetime, timedelta
from decimal import Decimal

from app.core.exceptions import Conflict

WINDOW = timedelta(seconds=120)


def minimum_bid(start: Decimal, highest: Decimal | None, increment: Decimal) -> Decimal:
    return start if highest is None else highest + increment


def validate_open(status: str, start: datetime, end: datetime, now: datetime) -> None:
    if status != "OPEN" or now < start or now >= end:
        raise Conflict("Auction is not accepting bids", status=status, end_time=end.isoformat())


def extended_deadline(end: datetime, now: datetime) -> datetime:
    # Includes the exact 120-second boundary. Call only after accepting a bid.
    return end + WINDOW if timedelta(0) < end - now <= WINDOW else end
