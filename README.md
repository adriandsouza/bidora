# Bidora

An INR marketplace for fixed-price purchases and live auctions, with local AI search
and product recommendations. Built with FastAPI, React and PostgreSQL.

## Screenshots

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/desktop-dark.png">
  <img alt="Bidora marketplace" src="docs/screenshots/desktop.png">
</picture>

[Mobile](docs/screenshots/mobile.png) · [Mobile dark theme](docs/screenshots/mobile-dark.png)

[Demo recording](artifacts/bidora-demo.mp4): 5 minutes 40 seconds, with captions.

## Key features

- Catalogue search, category/price filters, sorting and pagination.
- Product galleries, specifications, stock availability and listing types.
- Buyer accounts and protected admin product/auction management.
- Live bidding, masked history, anti-sniping, reserve prices and My Wins payment.
- Persistent cart, Buy Now, mock checkout and private order history.
- Natural-language search and embedding-based similar products.
- Light/dark themes, mobile layouts and Indian date/time formatting.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.12, uv, FastAPI, async SQLAlchemy 2, psycopg 3, Alembic |
| Database | PostgreSQL 17, pgvector |
| Frontend | React, TypeScript, Vite, Tailwind CSS, shadcn-style button |
| Client state/forms | TanStack Query, React Router, React Hook Form, Zod |
| Authentication | Argon2, JWT cookies, Origin and CSRF checks |
| AI | Ollama; configurable OpenAI-compatible hosted provider |
| Testing | Pytest, Ruff, ESLint, Playwright, GitHub Actions |

Frontend tooling uses Node.js 24 and pnpm 10.28.2. Dependency lockfiles are committed.

## Quick start

Install Docker Engine/Desktop with Compose 2.24 or later:

```sh
docker compose up --build
```

Open **http://localhost:8080**. API documentation: **http://localhost:8080/docs**.
No host installation of Python, Node.js, PostgreSQL or Ollama is needed.

Startup applies migrations and seeds 36 products across six categories. Database
state, models and the generated signing key persist in Docker volumes.
`docker compose down` stops the app; adding `-v` deletes persistent data.

Initial models total about 2.2 GB, plus container downloads. CPU inference needs no
GPU; allow at least 8 GB RAM, preferably 12 GB. Model downloads do not block browsing.
The marketplace falls back when AI is unavailable. Fonts and photographs are local.

Configuration is optional: copy `.env.example` to `.env` to override defaults.
Never commit API keys. Shared deployment requires replacing local credentials,
HTTPS/secure cookies, restricted origins and disabling demo seeding.

Three unbid furniture auctions initially end in 3, 6 and 9 minutes. Reset their timers
before a demonstration:

```sh
docker compose exec backend uv run python -m app.seed --reset-demo
```

This development-only command preserves bids, sales and unrelated data. Create a new
short auction in the admin page if these listings already have accepted bids.

## Demo credentials

| Role | Email | Password |
| --- | --- | --- |
| Admin | admin@bidora.example.com | BidoraDemo!2026 |
| Buyer | aanya@bidora.example.com | BidoraDemo!2026 |
| Buyer | rohan@bidora.example.com | BidoraDemo!2026 |

These are fictional local accounts. Public registration only creates buyers.

## Architecture overview

A modular monolith separates auth, catalogue, auctions, cart, orders and AI. Services
own explicit transactions; routers handle HTTP. React calls FastAPI through nginx
on the same origin. Workers close expired auctions and backfill product embeddings.

Money uses Decimal/NUMERIC and JSON strings. Orders snapshot purchased prices and
items. UTC timestamps display as `dd-mm-yyyy, HH:mm IST` in the browser.

[Architecture, data model and request diagrams](docs/architecture.md).

## Concurrency strategy

Bids lock the auction row with `SELECT FOR UPDATE`, then read database time and
validate the latest state. Accepted amounts and scoped request keys have uniqueness
constraints. The first bid may equal the starting price; later bids need an increment.

A valid bid in the final 120 seconds extends the existing deadline by 120 seconds.
The closing worker uses `SKIP LOCKED` and allocates the winner/order atomically.
Late bids are rejected even before the worker processes expiry.

Checkout locks the buyer, then auction and product IDs in consistent order. Stock,
orders and Buy Now closure commit together; declined mock payments roll back.
SSE checks committed state every second, with reconnection and fallback polling.

[Locking, lifecycle and transaction diagrams](docs/concurrency.md).

## AI features

**Natural-language search:** qwen2.5:3b extracts Pydantic-validated filters. SQLAlchemy
applies price/category/listing constraints, while pgvector ranks embedding similarity.
The model never generates SQL. Failures fall back to keyword search.

**Similar products:** nomic-embed-text embeds product descriptions, specifications,
categories and tags. Recommendations return available catalogue products and fall
back to category matches when source embeddings are unavailable.

Generation and embedding providers are independently configurable. Timeouts and
validated structured output keep model failures from blocking the marketplace.

[Provider design, embedding flow and benchmark command](docs/ai.md).

## Running tests

Backend tests use disposable PostgreSQL with pgvector:

```sh
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
docker compose -f docker-compose.test.yml down -v
```

With Node.js/pnpm installed and the application running:

```sh
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend typecheck
pnpm --dir frontend lint
pnpm --dir frontend build
pnpm --dir frontend exec playwright install --with-deps chromium
PLAYWRIGHT_BASE_URL=http://localhost:8080 pnpm --dir frontend test:e2e
```

Browser tests change demo inventory. Use a disposable application instance.
[Testing details](docs/testing.md) · [Development and debugging](docs/development.md).

## Known limitations and trade-offs

- SSE polls PostgreSQL per client; LISTEN/NOTIFY would reduce reads at larger scale.
- Exact vector scans suit the small catalogue. Search relevance has no formal benchmark.
- Cold inference can exceed the timeout. Hosted inference remains unverified without credentials.
- Mock payments omit shipping, tax, refunds and pending-winner payment expiry.
- Photos are representative; some listings share imagery. Admin selects one stored
  image and edits specifications as JSON. Auction edits stop after bidding or closure.
- Proxy bidding, a listing assistant and hosted deployment are optional and omitted.
- Offline asset/network checks do not prove a physically disconnected-machine restart.

With another week: add login throttling and observability, improve image management,
measure recommendation relevance and define payment-expiry behavior.
