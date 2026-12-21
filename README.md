# Bidora

A local-first INR marketplace with fixed-price purchases, live auctions and practical
AI-assisted discovery. The modular FastAPI backend uses PostgreSQL row locks for
bids, stock allocation and closure; the React storefront updates through SSE.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/desktop-dark.png">
  <img alt="Bidora marketplace" src="docs/screenshots/desktop.png">
</picture>

## Run

Install Docker Engine/Desktop with the Compose plugin (Compose 2.24+). No local
Python, Node, PostgreSQL or Ollama installation is required.

```sh
docker compose up --build
```

Open **http://localhost:8080**. Swagger: **http://localhost:8080/docs**.
Marketplace startup does not wait for model downloads. Initial language and embedding
models total about 2.2GB, plus container/dependency downloads. CPU inference needs
no GPU; allow around 8GB RAM minimum, preferably 12GB+. Persistent volumes retain
PostgreSQL data, models and the generated local JWT signing key.

`docker compose up -d --build` starts in the background. To stop without deleting
state: `docker compose down`. Never add `-v` unless you intend to delete demo data.
The repository has no external push or hosted deployment.

## Appearance

Use the moon/sun button in the header to switch between light and dark themes.
The first visit follows the system appearance; explicit choices are saved locally
and applied before the page paints on subsequent visits. The palette uses shared
CSS variables across the storefront, forms, tables and auction/payment states.

The design takes inspiration from Apple's restrained product presentation while
retaining Bidora branding: centered typography, neutral surfaces, blue actions,
compact translucent navigation and rounded photography. The homepage highlights
available Buy Now products; the full catalogue and live-auction views retain all
listing types. Fonts and images remain locally bundled.

Dates use `dd-mm-yyyy, HH:mm IST` with a 24-hour clock, for example
`21-12-2026, 18:30 IST`. Admin auction times use `dd-mm-yyyy HH:mm` and always
represent Indian Standard Time, regardless of the device timezone. The API and
database continue to store timezone-aware UTC timestamps.

## Local demonstration accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@bidora.example.com | BidoraDemo!2026 |
| Buyer | aanya@bidora.example.com | BidoraDemo!2026 |
| Buyer | rohan@bidora.example.com | BidoraDemo!2026 |

These are local-only fictional accounts. Disable demo seeding for a shared deployment
and provision real identities and secrets separately. Public registration always
creates buyers; there is no buyer-accessible role promotion endpoint.

## Configuration

Compose works without an `.env` file. Copy `.env.example` to `.env` to override values.
Do not commit `.env` or hosted API keys. For production, supply a strong JWT_SECRET,
replace the local PostgreSQL password, set COOKIE_SECURE=true behind HTTPS, restrict
ALLOWED_ORIGINS to your actual browser origin and set SEED_DEMO=false. The application
is a take-home demonstration, not a production payment processor.

Generation and embeddings are independently configurable with AI_PROVIDER and
EMBEDDING_PROVIDER (`ollama` or `hosted`). See [AI documentation](docs/ai.md) for model
identity, hosted settings and timeout behavior. `/api/ai/status` reports readiness
and embedding coverage. No hosted provider key is required for local operation.

## Features

- Registration, login, logout with server-side session revocation, role checks,
  Argon2 passwords, HttpOnly JWT cookies, Origin and CSRF protection.
- Catalogue filtering by category, price and listing type; keyword/semantic search,
  sorting and pagination; specifications, local photos and responsive product details.
- Protected product creation/editing and auction configuration. Existing auction
  rules cannot be edited once bidding starts; sold auctions cannot be reopened.
- Manual bidding, scoped request idempotency, minimum increments, anti-sniping,
  masked history, live snapshots and fallback polling.
- Recoverable auction-closing worker, reserve evaluation, unique winner allocation,
  My Bids, My Wins and mock winner payment.
- Persistent bag, quantity updates, atomic checkout, fixed-stock and Buy Now race
  protection, payment decline simulation and private order history/detail.
- Ollama structured search, pgvector recommendations, hosted adapters, source
  fingerprints, embedding regeneration and graceful model-offline behavior.
- 36 products across six categories, balanced listing types, seeded bid histories,
  reserve/no-reserve examples and short demonstration auctions.
- uv/pnpm lockfiles, Docker Compose, CI checks and PostgreSQL/browser tests.

## Architecture

```mermaid
flowchart LR
 Browser[React + TypeScript] --> Nginx[nginx]
 Nginx --> API[FastAPI modular monolith]
 API --> DB[(PostgreSQL + pgvector)]
 API --> AI[Ollama / hosted HTTP]
 Worker[Closure worker] --> DB
 Backfill[Embedding worker] --> DB
 Backfill --> AI
```

Domain tables and relationships, constraints/index rationale and module boundaries
are documented in [architecture.md](docs/architecture.md). The ER diagram is there.
Python follows explicit domain services rather than generic repository inheritance.

## Auction correctness

An auction starts in OPEN, with start_time determining when bids may begin. Its
terminal states are SOLD and NO_SALE. OPEN → SOLD happens at successful Buy Now or
reserve-met expiry; OPEN → NO_SALE happens at expiry without an eligible winner.
Bids require `start_time <= database_time < end_time` and are rejected after the
deadline even if the worker has not run yet.

Each bid transaction locks the auction with SELECT FOR UPDATE and then reads
clock_timestamp(), ensuring time spent waiting for a lock does not grant a late bid.
The first accepted amount may equal the starting price. Later amounts require the
current highest plus increment. A unique auction/amount constraint is a second
safeguard. A duplicate retry key returns its prior accepted bid; reusing it with a
different amount conflicts. HTTP 409 reports the latest price/minimum for low bids.

A valid bid in the final 120 seconds, including the exact boundary, extends the
existing deadline by exactly 120 seconds. Rejected bids never extend it. Subsequent
bids can extend again when they enter the new final window. The worker scans roughly
every second with row locks and SKIP LOCKED, rechecks expiry, and creates a unique
pending-payment winner order only if reserve is met. Its work recovers after restart.

Checkout serializes each buyer's cart operations, locks auction IDs ascending, then
product IDs ascending. It rereads prices and inventory and commits paid order items,
stock decrements and any Buy Now closure together. Failed mock payments roll back.
A bag item never reserves stock. Hybrid Buy Now remains available after bids until
sale/expiry; an accepted bid does not disable it. Repeat successful checkout keys
return the same order. Repeat payment on a paid order is a no-op.

SSE sends committed PostgreSQL snapshots every second and reconciles on reconnect;
3-second client polling is a fallback. Connections are released between snapshots,
not held for the browser lifetime. Server timestamps correct countdown clock skew.
This deliberately favors a simple database-backed design over WebSockets. At larger
scale, LISTEN/NOTIFY fanout would reduce repeated per-client reads.

See [concurrency.md](docs/concurrency.md) for further details.

## Demo workflow

The initial seed is idempotent. Three unbid furniture auctions initially end in
3, 6 and 9 minutes. Model downloads do not delay marketplace startup, so reset the
unbid demo timers immediately before recording:

```sh
docker compose exec backend uv run python -m app.seed --reset-demo
```

The reset only touches tagged unbid, unsold auctions and preserves unrelated data.
It will not erase real accepted bids to recreate a timer. For a previously bid demo,
create another short auction in the admin page. Follow the [seven-minute demo script](docs/demo-script.md).
[Interview preparation](docs/interview-preparation.md) explains the design for Node.js engineers.

## Tests and verification

Python tests require a disposable migrated PostgreSQL database with pgvector, not
SQLite. From `backend`, with uv and Python 3.12 installed:

```sh
uv sync --locked
export DATABASE_URL="$BIDORA_TEST_DATABASE_URL"
export JWT_SECRET="isolated-test-only-secret-not-for-deployment"
uv run alembic upgrade head
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Do not point test commands at a shared/demo database: integration tests insert
fixtures and closure scans process expired rows. CI provisions its own database.
A Docker-only suite creates a separate disposable PostgreSQL service:

```sh
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
docker compose -f docker-compose.test.yml down -v
```

For local frontend development, use **Node.js 24** (`nvm use` from the repository
root) and pnpm 10.28.2. Docker and CI use the same Node major version.

From `frontend`:

```sh
pnpm install --frozen-lockfile
pnpm typecheck
pnpm lint
pnpm build
pnpm exec playwright install --with-deps chromium
PLAYWRIGHT_BASE_URL=http://localhost:8080 pnpm test:e2e
```

Run Compose first for browser tests. They use local demo users, consume some fixed
stock and add accepted bids; they must run against development data. Test projects
cover desktop and mobile, two independent buyer contexts and mock checkout failure.
The UI tests also prohibit external asset requests.

Actual executed checks and their limits are recorded in [verification.md](docs/verification.md).
Screenshots are real Playwright captures, not mockups. GitHub Actions is configured;
its remote execution has not been observed because this repository has not been pushed.

## AI, offline operation and limitations

Both mandatory AI features ran against real local inference: structured search
returned an INR ceiling of 50000 for “red leather sofa under 50k”, and all 36 products
received real embeddings. Similar-product retrieval returned actual stored products.
Stopping Ollama was tested: ordinary keyword search continued with a fallback indicator.
Initial language model load can exceed the default budget on slower CPUs; the UI
remains usable and the budget is configurable.

After image/model/dependency downloads and Docker builds, `docker compose up -d`
reuses local images and volumes. Fonts, photographs and browser code are bundled.
An external-request-blocking browser test verifies storefront assets; a complete
machine-disconnected restart has not been performed. Hosted operation needs internet.

Known trade-offs: exact vector scans suit this catalogue; SSE currently polls the DB;
orders have mock payments without shipping/tax/refund flows or payment-expiry policy;
photos are representative and some listings share category imagery; product galleries
support multiple stored images but the admin form currently selects one local image;
admin specifications use an editable JSON object. Proxy bidding and the optional
listing assistant are not implemented. Hosted inference is implemented but unverified
without credentials. See [AI docs](docs/ai.md) for the reproducible benchmark command.

With another week: expand end-to-end authorization/admin cases, add bounded login
throttling and password-work offloading, tracing/metrics, richer image management,
semantic relevance evaluation, payment expiry and sale reason tracking; adopt
LISTEN/NOTIFY only after measuring connection demand. Proxy bidding needs a separate,
fully tested deterministic resolution design.

## Requirements coverage

| Area | Delivered / verification |
|---|---|
| Stack, modules, normalized schema | Implemented; migrations executed on PostgreSQL |
| Authentication and authorization | Implemented; buyer/admin and order isolation tested |
| Catalogue and admin | Implemented; discovery and admin API fixture creation exercised |
| Bids and anti-sniping | Implemented; increment, timing, retries and 20-way races tested |
| Closure, reserve and winner payment | Implemented; closure and unique allocation tested |
| SSE and fallback polling | Implemented; two independent buyers verified |
| Cart, Buy Now and checkout | Implemented; stock races, conflicts and rollback tested |
| Structured search and recommendations | Real local inference and pgvector retrieval verified |
| Hosted AI adapter | Implemented; unverified without credentials |
| Compose, seed, models and persistence | Built and started; migrations, seed and 36 embeddings verified |
| Frontend quality | Strict TS, ESLint, build and 8 desktop/mobile browser cases pass |
| CI | Configured; remote execution unverified |
| Offline operation | Local assets verified with external requests blocked; full disconnected restart unverified |
| Documentation and benchmark | Included; measured local results committed |
| Proxy bidding / proxy configuration schema | Optional bonus not implemented |
| Seller listing assistant | Optional feature not implemented |

Before submission: review the documented UI/data trade-offs, record the demo with
fresh unbid timers, and optionally configure hosted credentials to run its adapter
and comparative benchmark. Confirm whether the evaluator requires a disconnected
restart beyond the local-asset/offline-provider checks already performed.

## Support policy

Use long-supported runtime/database releases and maintained stable libraries. These
are different policies: React, FastAPI and most tooling do not provide an LTS label.
A pinned version or passing tests does not create an LTS/security guarantee.

Reviewed on 21 December 2026:

| Component | Selected series | Upstream policy |
|---|---|---|
| Node.js | 24 | Maintenance LTS through April 2028 |
| Python | 3.12 | Security support through October 2028; assignment requires 3.12 |
| PostgreSQL | 17 | Supported through November 2029 |
| SQLAlchemy | 2.0.59 | Maintenance branch; assignment requires 2.0 |
| Vite | 6.4.6 | Supported security-maintenance branch |
| ESLint | 10 | Current supported stable major |
| nginx | 1.30.9 | Current stable release series |

Sources: [Node](https://github.com/nodejs/Release),
[Python](https://devguide.python.org/versions/),
[PostgreSQL](https://www.postgresql.org/support/versioning/),
[SQLAlchemy](https://www.sqlalchemy.org/download.html),
[Vite](https://vite.dev/releases), [ESLint](https://eslint.org/version-support/),
[nginx](https://nginx.org/en/download.html).

Other libraries retain tested, pinned stable versions; this review does not certify
that every dependency has a formal support commitment or is free of advisories.
Recheck these windows before deployment and update lockfiles with regression tests.
