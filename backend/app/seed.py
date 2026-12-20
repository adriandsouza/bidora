import asyncio
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select, text

from app.auctions.models import Auction, Bid
from app.catalogue.models import Category, Product, ProductImage
from app.core.config import settings
from app.core.database import Session
from app.core.security import passwords
from app.users.models import User

DATA = {
    "Furniture": [
        ("Marlow leather lounge chair", 18900, "Cognac leather; solid oak frame; reading chair"),
        ("Alder red leather sofa", 45900, "Red leather; three seats; living room sofa"),
        (
            "Ergo mesh office chair",
            12900,
            "Adjustable lumbar support; breathable mesh; work from home",
        ),
        ("Mango wood writing desk", 16900, "Solid mango wood; 120 cm; two drawers"),
        ("Nordic oak bedside table", 5900, "Natural oak; soft-close drawer; compact"),
        ("Woven accent armchair", 8900, "Rattan weave; walnut frame; hand finished"),
    ],
    "Electronics": [
        (
            "Studio wireless headphones",
            8900,
            "Active noise cancelling; 40 hours battery; Bluetooth",
        ),
        ("Creator gaming laptop 16GB", 74900, "16GB RAM; 512GB SSD; RTX 4050; 15.6 inch"),
        ("Pocket Bluetooth speaker", 3900, "Water resistant; 12 hour battery; portable"),
        ("Mechanical keyboard TKL", 6900, "Hot swap switches; USB-C; compact"),
        ("27 inch IPS monitor", 18900, "QHD display; 100 Hz; adjustable stand"),
        ("Mirrorless travel camera", 55900, "24MP sensor; kit lens; 4K video"),
    ],
    "Watches": [
        ("Automatic field watch", 14900, "Sapphire crystal; automatic movement; 38mm"),
        ("Minimalist dress watch", 7900, "Japanese quartz; leather strap; 40mm"),
        ("Heritage chronograph", 18900, "Steel case; chronograph; 42mm"),
        ("Everyday steel watch", 5900, "Quartz movement; steel bracelet; 36mm"),
        ("Sport dive watch", 22900, "200m water resistance; rotating bezel"),
        ("Vintage brass desk clock", 4900, "Brass finish; silent quartz; analogue"),
    ],
    "Home & Living": [
        ("Ceramic pour-over coffee set", 3900, "Stoneware dripper; server; handmade"),
        ("Amber glass table lamp", 5900, "Warm ambient lighting; E27 socket"),
        ("Linen cushion pair", 2900, "Natural flax linen; 45cm; removable covers"),
        ("Handwoven wool rug", 12900, "Wool blend; 150 by 200cm; geometric"),
        ("Cast iron Dutch oven", 6900, "5 litre; enamel finish; induction compatible"),
        ("Teak serving bowl", 2400, "Solid teak; food safe finish; 28cm"),
    ],
    "Outdoors": [
        ("Weekend canvas backpack", 4900, "24 litre; waxed canvas; padded straps"),
        ("Lightweight hiking tent", 11900, "Two person; waterproof fly; compact"),
        ("Trail trekking shoes", 5900, "Grippy sole; breathable mesh; reinforced toe"),
        ("Insulated travel flask", 1900, "750ml; stainless steel; vacuum insulated"),
        ("Folding camp chair", 3400, "Aluminium frame; carry bag; 120kg rating"),
        ("City commuter bicycle", 18900, "Seven speeds; steel frame; 700c wheels"),
    ],
    "Collectibles": [
        ("Indian botanical print set", 3900, "Six archival art prints; A4; unframed"),
        ("Vintage film camera", 12900, "35mm film; manual focus; refurbished"),
        ("Handcrafted brass telescope", 7900, "Decorative brass; wooden tripod; vintage style"),
        ("Classic vinyl record collection", 5900, "Five pre-owned records; graded VG"),
        ("Artisan chess board", 8900, "Walnut and maple; hand carved pieces"),
        ("Limited edition ceramic vase", 4900, "Numbered studio pottery; 30cm; signed"),
    ],
}


PHOTOS = {
    "Marlow leather lounge chair": "chair",
    "Ergo mesh office chair": "office-chair",
    "Mango wood writing desk": "desk",
    "Woven accent armchair": "accent-chair",
    "Creator gaming laptop 16GB": "laptop",
    "Pocket Bluetooth speaker": "speaker",
    "Mechanical keyboard TKL": "keyboard",
    "27 inch IPS monitor": "monitor",
    "Mirrorless travel camera": "camera",
    "Amber glass table lamp": "lamp",
    "Handwoven wool rug": "rug",
    "Ceramic pour-over coffee set": "coffee",
    "Weekend canvas backpack": "backpack",
    "Trail trekking shoes": "shoes",
    "City commuter bicycle": "bicycle",
    "Vintage film camera": "film-camera",
    "Artisan chess board": "chess",
    "Classic vinyl record collection": "vinyl",
}


async def seed(reset=False):
    if reset and settings.environment != "development":
        raise RuntimeError("Demo timer reset is development-only")
    async with Session.begin() as s:
        await s.execute(text("SELECT pg_advisory_xact_lock(719204)"))
        now = await s.scalar(select(func.clock_timestamp()))
        if reset:
            auctions = (
                await s.scalars(
                    select(Auction)
                    .join(Product)
                    .where(Product.tags.contains(["demo-short"]))
                    .order_by(Auction.id)
                    .with_for_update()
                )
            ).all()
            changed = 0
            for i, a in enumerate(auctions):
                bids = await s.scalar(
                    select(func.count()).select_from(Bid).where(Bid.auction_id == a.id)
                )
                if bids or a.status == "SOLD":
                    continue
                a.status = "OPEN"
                a.start_time = now - timedelta(minutes=1)
                a.end_time = now + timedelta(minutes=3 * (i + 1))
                a.revision += 1
                changed += 1
            print(f"Reset {changed} unbid demo auctions; bid histories and sales preserved")
            return
        users = []
        for email, name, role in [
            ("admin@bidora.example.com", "Bidora Admin", "ADMIN"),
            ("aanya@bidora.example.com", "Aanya Shah", "BUYER"),
            ("rohan@bidora.example.com", "Rohan Mehta", "BUYER"),
        ]:
            user = await s.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(
                    email=email,
                    name=name,
                    role=role,
                    password_hash=passwords.hash("BidoraDemo!2026"),
                )
                s.add(user)
                await s.flush()
            users.append(user)
        for ci, (name, items) in enumerate(DATA.items()):
            c = await s.scalar(select(Category).where(Category.name == name))
            if c is None:
                c = Category(name=name)
                s.add(c)
                await s.flush()
            for i, (title, price, spec) in enumerate(items):
                if await s.scalar(select(Product.id).where(Product.title == title)):
                    continue
                kind = ["FIXED_PRICE", "AUCTION", "AUCTION_WITH_BUY_NOW"][i % 3]
                tags = ["demo-short"] if ci == 0 and kind != "FIXED_PRICE" else [name.lower()]
                p = Product(
                    category_id=c.id,
                    title=title,
                    description=f"{title} brings considered design and reliable everyday performance. {spec}. Carefully selected for the Bidora collection. See specifications for details.",
                    price=Decimal(price),
                    stock=8 if kind == "FIXED_PRICE" else 1,
                    listing_type=kind,
                    specifications={"Details": spec, "Condition": "New"},
                    tags=tags,
                )
                s.add(p)
                await s.flush()
                image = ["furniture", "electronics", "watches", "home", "outdoors", "collectibles"][
                    ci
                ]
                s.add(
                    ProductImage(
                        product_id=p.id,
                        path=f"/images/{PHOTOS.get(title, image)}.jpg",
                        alt=title,
                        position=0,
                    )
                )
                if kind != "FIXED_PRICE":
                    minutes = (
                        (3, 6, 9, 45)[[1, 2, 4, 5].index(i)] if ci == 0 else 120 + ci * 60 + i * 10
                    )
                    a = Auction(
                        product_id=p.id,
                        start_time=now - timedelta(minutes=20),
                        end_time=now + timedelta(minutes=minutes),
                        starting_price=Decimal(price) * Decimal(".6"),
                        minimum_increment=Decimal("100"),
                        reserve_price=Decimal(price) * Decimal(".75") if i % 2 else None,
                    )
                    s.add(a)
                    await s.flush()
                    if ci > 0 and i == 1:
                        for n in range(2):
                            amount = a.starting_price + Decimal(100) * n
                            s.add(
                                Bid(
                                    auction_id=a.id,
                                    user_id=users[n + 1].id,
                                    amount=amount,
                                    request_key=f"seed-{a.id}-{n}",
                                )
                            )
                            a.highest_bid = amount
                            a.highest_bidder_id = users[n + 1].id
                            a.revision += 1
    print("Demo seed complete")


if __name__ == "__main__":
    asyncio.run(seed("--reset-demo" in sys.argv))
