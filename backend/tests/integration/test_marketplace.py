import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.auctions.models import Auction
from app.auctions.service import close_expired, place_bid
from app.cart.models import Cart, CartItem
from app.catalogue.models import Category, Product
from app.core.database import Session
from app.core.exceptions import Conflict
from app.core.security import passwords
from app.main import app
from app.orders.models import Order
from app.orders.service import checkout, pay
from app.users.models import User


@pytest_asyncio.fixture
async def fixture():
    async with Session.begin() as s:
        suffix = uuid4().hex
        users = [
            User(
                email=f"{suffix}{i}@example.com",
                name=f"Buyer {i}",
                role="BUYER",
                password_hash=passwords.hash("TestingPassword!123"),
            )
            for i in range(2)
        ]
        c = Category(name=suffix)
        s.add_all([c, *users])
        await s.flush()
        p = Product(
            category_id=c.id,
            title="Test product " + suffix,
            description="Test description",
            price=Decimal("1000"),
            stock=1,
            listing_type="AUCTION_WITH_BUY_NOW",
        )
        s.add(p)
        await s.flush()
        now = await s.scalar(select(func.clock_timestamp()))
        a = Auction(
            product_id=p.id,
            start_time=now - timedelta(minutes=1),
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("100"),
            minimum_increment=Decimal("10"),
        )
        s.add(a)
        await s.flush()
        return a.id, p.id, [u.id for u in users]


async def bid(a, u, amount="100", request=None):
    async with Session() as s:
        return await place_bid(s, a, u, Decimal(amount), request or uuid4().hex)


async def modify(a, **values):
    async with Session.begin() as s:
        row = await s.get(Auction, a)
        for k, v in values.items():
            setattr(row, k, v)


async def cart_for(user, p):
    async with Session.begin() as s:
        cart = Cart(user_id=user)
        s.add(cart)
        await s.flush()
        s.add(CartItem(cart_id=cart.id, product_id=p, quantity=1))


async def buy(user, request=None, fail=False):
    async with Session() as s:
        return await checkout(s, user, request or uuid4().hex, fail)


@pytest.mark.parametrize("state", ["future", "expired", "closed"])
async def test_ineligible_auctions(fixture, state):
    a, _, users = fixture
    async with Session.begin() as s:
        now = await s.scalar(select(func.clock_timestamp()))
    await modify(
        a,
        **(
            {"start_time": now + timedelta(minutes=5)}
            if state == "future"
            else {"end_time": now - timedelta(seconds=1)}
            if state == "expired"
            else {"status": "NO_SALE"}
        ),
    )
    with pytest.raises(Conflict):
        await bid(a, users[0])


async def test_increment_and_invalid_bid(fixture):
    a, _, users = fixture
    await bid(a, users[0])
    with pytest.raises(Conflict):
        await bid(a, users[1], "109.99")
    await bid(a, users[1], "110")
    async with Session() as s:
        assert (await s.get(Auction, a)).highest_bid == Decimal("110")


async def test_bid_retry_and_key_mismatch(fixture):
    a, _, users = fixture
    first = await bid(a, users[0], request="retry-key")
    assert await bid(a, users[0], request="retry-key") == first
    with pytest.raises(Conflict):
        await bid(a, users[0], "110", request="retry-key")


@pytest.mark.parametrize("seconds,extends", [(119, True), (121, False)])
async def test_anti_sniping(fixture, seconds, extends):
    a, _, users = fixture
    async with Session() as s:
        now = await s.scalar(select(func.clock_timestamp()))
    end = now + timedelta(seconds=seconds)
    await modify(a, end_time=end)
    await bid(a, users[0])
    async with Session() as s:
        assert (await s.get(Auction, a)).end_time == end + (
            timedelta(seconds=120) if extends else timedelta()
        )


async def test_rejected_bid_never_extends(fixture):
    a, _, users = fixture
    async with Session() as s:
        now = await s.scalar(select(func.clock_timestamp()))
    end = now + timedelta(seconds=60)
    await modify(a, end_time=end)
    with pytest.raises(Conflict):
        await bid(a, users[0], "99")
    async with Session() as s:
        assert (await s.get(Auction, a)).end_time == end


@pytest.mark.parametrize(
    "reserve,has_bid,sold", [(None, False, False), ("100", True, True), ("500", True, False)]
)
async def test_closure_reserve_and_idempotency(fixture, reserve, has_bid, sold):
    a, p, users = fixture
    if has_bid:
        await bid(a, users[0])
    async with Session() as s:
        now = await s.scalar(select(func.clock_timestamp()))
    await modify(
        a, end_time=now - timedelta(seconds=1), reserve_price=Decimal(reserve) if reserve else None
    )

    async def close():
        async with Session() as s:
            return await close_expired(s)

    await asyncio.gather(close(), close())
    await close()
    async with Session() as s:
        assert (await s.get(Auction, a)).status == ("SOLD" if sold else "NO_SALE")
        assert await s.scalar(
            select(func.count()).select_from(Order).where(Order.auction_id == a)
        ) == int(sold)


async def test_concurrent_different_bids(fixture):
    a, _, users = fixture
    results = await asyncio.gather(
        bid(a, users[0], "100"), bid(a, users[1], "110"), return_exceptions=True
    )
    assert any(isinstance(x, int) for x in results)
    async with Session() as s:
        assert (await s.get(Auction, a)).highest_bid == Decimal("110")


async def test_checkout_idempotency_and_payment(fixture):
    a, p, users = fixture
    await cart_for(users[0], p)
    order = await buy(users[0], request="checkout-retry")
    assert await buy(users[0], request="checkout-retry") == order
    async with Session() as s:
        await pay(s, order, users[0], False)
    async with Session() as s:
        assert (await s.get(Product, p)).stock == 0
        assert (await s.get(Auction, a)).status == "SOLD"
    with pytest.raises(Conflict):
        await bid(a, users[1])


async def test_failed_checkout_rolls_back(fixture):
    a, p, users = fixture
    await cart_for(users[0], p)
    with pytest.raises(Conflict):
        await buy(users[0], fail=True)
    async with Session() as s:
        assert (await s.get(Product, p)).stock == 1
        assert (await s.get(Auction, a)).status == "OPEN"
        assert (
            await s.scalar(select(func.count()).select_from(Order).where(Order.user_id == users[0]))
            == 0
        )


async def test_stock_race(fixture):
    a, p, users = fixture
    async with Session.begin() as s:
        auction = await s.get(Auction, a)
        await s.delete(auction)
        product = await s.get(Product, p)
        product.listing_type = "FIXED_PRICE"
    for u in users:
        await cart_for(u, p)
    results = await asyncio.gather(*(buy(u) for u in users), return_exceptions=True)
    assert sum(isinstance(x, int) for x in results) == 1
    async with Session() as s:
        assert (await s.get(Product, p)).stock == 0


async def test_bid_races_buy_now(fixture):
    a, p, users = fixture
    await cart_for(users[1], p)
    await asyncio.gather(bid(a, users[0]), buy(users[1]), return_exceptions=True)
    async with Session() as s:
        auction = await s.get(Auction, a)
        assert auction.status == "SOLD"
        assert (await s.get(Product, p)).stock == 0
        assert (
            await s.scalar(select(func.count()).select_from(Order).where(Order.user_id == users[1]))
            == 1
        )


async def test_bid_races_closure(fixture):
    a, _, users = fixture
    async with Session() as s:
        now = await s.scalar(select(func.clock_timestamp()))
    await modify(a, end_time=now - timedelta(seconds=1))

    async def close():
        async with Session() as s:
            await close_expired(s)

    results = await asyncio.gather(bid(a, users[0]), close(), return_exceptions=True)
    assert isinstance(results[0], Conflict)
    async with Session() as s:
        assert (await s.get(Auction, a)).status == "NO_SALE"


async def test_authorization_and_isolation(fixture):
    _, p, users = fixture
    await cart_for(users[0], p)
    order = await buy(users[0])
    async with Session() as s:
        user = await s.get(User, users[1])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"Origin": "http://localhost:8080"},
    ) as client:
        assert (await client.get("/api/admin/products")).status_code == 401
        response = await client.post(
            "/api/auth/login", json={"email": user.email, "password": "TestingPassword!123"}
        )
        assert response.status_code == 200
        assert (await client.get("/api/admin/products")).status_code == 403
        assert (await client.get(f"/api/orders/{order}")).status_code == 404
        assert (await client.get("/api/cart")).json()["items"] == []
        assert (await client.put(f"/api/cart/{p}", json={"quantity": 1})).status_code == 403
        client.cookies.delete("csrf")
        assert (
            await client.put(f"/api/cart/{p}", json={"quantity": 1}, headers={"X-CSRF-Token": ""})
        ).status_code == 403


async def test_ai_invalid_response_fallback(monkeypatch):
    from app.ai.providers.clients import OllamaProvider

    async def invalid(*args, **kwargs):
        return "not-json"

    monkeypatch.setattr(OllamaProvider, "generate", invalid)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/products", params={"q": "test", "smart": "true"})
        assert response.status_code == 200
        assert response.json()["ai_fallback"] is True


async def test_ai_timeout_fallback(monkeypatch):
    from app.ai.providers.clients import OllamaProvider

    async def timeout(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(OllamaProvider, "generate", timeout)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/api/products", params={"q": "test", "smart": "true"})).json()[
            "ai_fallback"
        ] is True


async def test_similar_excludes_current(fixture):
    _, p, _ = fixture
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(f"/api/products/{p}/similar")
        assert response.status_code == 200
        assert all(item["id"] != p for item in response.json())


async def test_twenty_http_requests_one_accepted(fixture):
    from app.auctions.models import Bid

    a, _, users = fixture
    async with Session() as s:
        user = await s.get(User, users[0])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"Origin": "http://localhost:8080"},
    ) as client:
        login = await client.post(
            "/api/auth/login", json={"email": user.email, "password": "TestingPassword!123"}
        )
        assert login.status_code == 200
        headers = {"X-CSRF-Token": client.cookies["csrf"]}
        gate = asyncio.Event()

        async def attempt(i):
            await gate.wait()
            return await client.post(
                f"/api/auctions/{a}/bids",
                json={"amount": "100"},
                headers={**headers, "Idempotency-Key": f"concurrent-http-{i}"},
            )

        tasks = [asyncio.create_task(attempt(i)) for i in range(20)]
        gate.set()
        responses = await asyncio.gather(*tasks)
        assert sum(r.status_code == 200 for r in responses) == 1
        assert sum(r.status_code == 409 for r in responses) == 19
    async with Session() as s:
        assert await s.scalar(select(func.count()).select_from(Bid).where(Bid.auction_id == a)) == 1
        assert (await s.get(Auction, a)).highest_bid == Decimal("100")


async def test_search_without_embeddings_preserves_interpreted_filters(fixture, monkeypatch):
    from app.ai.providers.clients import OllamaProvider
    from app.ai.search.schemas import SearchIntent
    from app.core.config import settings

    _, product_id, _ = fixture
    async with Session() as session:
        product = await session.get(Product, product_id)
        category = await session.get(Category, product.category_id)
    intent = SearchIntent(
        semantic_query="Test product", category=category.name, max_price=Decimal("200")
    )

    async def generate(*args, **kwargs):
        return intent.model_dump_json()

    async def embed(*args, **kwargs):
        return [1.0] + [0.0] * (settings.embedding_dimensions - 1)

    monkeypatch.setattr(OllamaProvider, "generate", generate)
    monkeypatch.setattr(OllamaProvider, "embed", embed)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(
            "/api/products", params={"q": "test", "smart": "true", "auction_only": "true"}
        )
    assert response.status_code == 200
    result = response.json()
    assert result["ai_fallback"] is True
    assert result["filters"] == intent.model_dump(mode="json")
    assert [item["id"] for item in result["items"]] == [product_id]


async def test_admin_roundtrip_preserves_product_and_auction_fields(fixture):
    _, product_id, users = fixture
    async with Session.begin() as session:
        user = await session.get(User, users[0])
        user.role = "ADMIN"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"Origin": "http://localhost:8080"},
    ) as client:
        response = await client.post(
            "/api/auth/login", json={"email": user.email, "password": "TestingPassword!123"}
        )
        assert response.status_code == 200
        # Add an image through the same admin update path used by the form.
        product = await client.get(f"/api/admin/products/{product_id}")
        body = product.json()
        body.update(
            title="Edited auction title",
            specifications={"Condition": "New"},
            tags=["edited"],
            reserve_price="150.00",
        )
        response = await client.put(
            f"/api/admin/products/{product_id}",
            json=body,
            headers={"X-CSRF-Token": client.cookies["csrf"]},
        )
        assert response.status_code == 200
        updated = (await client.get(f"/api/admin/products/{product_id}")).json()
        assert updated == body
        public = (await client.get(f"/api/products/{product_id}")).json()
        assert public["title"] == body["title"]
        assert "reserve_price" not in public["auction"]


async def test_registration_role_validation_and_logout_revocation():
    email = f"registration-{uuid4().hex}@example.com"
    body = {"email": email, "password": "TestingPassword!123", "name": "New Buyer"}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Origin": "http://localhost:8080"},
    ) as client:
        promoted = await client.post("/api/auth/register", json={**body, "role": "ADMIN"})
        assert promoted.status_code == 422
        registered = await client.post("/api/auth/register", json=body)
        assert registered.status_code == 201
        assert registered.json()["role"] == "BUYER"
        assert "password_hash" not in registered.json()
        assert any(
            cookie.startswith("session=") and "httponly" in cookie.lower()
            for cookie in registered.headers.get_list("set-cookie")
        )
        client.headers["X-CSRF-Token"] = client.cookies["csrf"]
        assert (await client.post("/api/auth/register", json=body)).status_code == 409
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test", cookies=dict(client.cookies)
        ) as other:
            assert (await other.get("/api/auth/me")).status_code == 200
            assert (await client.post("/api/auth/logout")).status_code == 204
            assert (await client.get("/api/auth/me")).status_code == 401
            assert (await other.get("/api/auth/me")).status_code == 401


async def test_checkout_preserves_paise_in_order_details(fixture):
    _, source_id, users = fixture
    async with Session.begin() as session:
        source = await session.get(Product, source_id)
        product = Product(
            category_id=source.category_id,
            title="Decimal price product",
            description="A fixed-price item with paise for exact checkout verification.",
            price=Decimal("0.10"),
            stock=3,
            listing_type="FIXED_PRICE",
        )
        session.add(product)
        await session.flush()
        product_id = product.id
        cart = Cart(user_id=users[0])
        session.add(cart)
        await session.flush()
        session.add(CartItem(cart_id=cart.id, product_id=product_id, quantity=3))
        user = await session.get(User, users[0])
        email = user.email
    order_id = await buy(users[0])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"Origin": "http://localhost:8080"},
    ) as client:
        response = await client.post(
            "/api/auth/login", json={"email": email, "password": "TestingPassword!123"}
        )
        assert response.status_code == 200
        response = await client.get(f"/api/orders/{order_id}")
        assert response.status_code == 200
        order = response.json()
        assert order["total"] == "0.30"
        assert order["items"][0]["unit_price"] == "0.10"
        assert order["items"][0]["line_total"] == "0.30"
    async with Session() as session:
        assert (await session.get(Product, product_id)).stock == 0


async def test_api_docs_serve_local_assets():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/docs")
        assert response.status_code == 200
        assert "cdn.jsdelivr.net" not in response.text
        for name in ("swagger-ui-bundle.js", "swagger-ui.css"):
            path = "/api/docs-assets/" + name
            assert path in response.text
            assert (await client.get(path)).status_code == 200


async def test_winner_orders_show_item_title_and_remain_private(fixture):
    auction_id, product_id, users = fixture
    await bid(auction_id, users[0])
    async with Session() as session:
        now = await session.scalar(select(func.clock_timestamp()))
        product = await session.get(Product, product_id)
        title = product.title
        buyers = [await session.get(User, user_id) for user_id in users]
        emails = [buyer.email for buyer in buyers]
    await modify(auction_id, end_time=now - timedelta(seconds=1))
    async with Session() as session:
        await close_expired(session)
    for index, email in enumerate(emails):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Origin": "http://localhost:8080"},
        ) as client:
            login = await client.post(
                "/api/auth/login", json={"email": email, "password": "TestingPassword!123"}
            )
            assert login.status_code == 200
            response = await client.get("/api/orders")
            assert response.status_code == 200
            orders = response.json()
            if index == 0:
                assert len(orders) == 1
                assert orders[0]["auction_id"] == auction_id
                assert orders[0]["title"] == title
                assert orders[0]["status"] == "PENDING_PAYMENT"
            else:
                assert orders == []
