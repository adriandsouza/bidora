# Bidora

A local-first INR marketplace with fixed-price purchases, live auctions and practical
AI-assisted discovery. The modular FastAPI backend uses PostgreSQL row locks for
bids, stock allocation and closure; the React storefront updates through SSE.

<details>
<summary>Storefront screenshot</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/desktop-dark.png">
  <img alt="Bidora marketplace" src="docs/screenshots/desktop.png">
</picture>

</details>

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
EMBEDDING_PROVIDER (`ollama` or `hosted`). Hosted configuration uses HOSTED_BASE_URL,
HOSTED_API_KEY, HOSTED_LLM_MODEL and HOSTED_EMBEDDING_MODEL; see `.env.example`.
The hosted service must support schema-constrained JSON and the configured embedding
dimensions. `/api/ai/status` reports local model readiness and matching embedding
coverage. No hosted provider key is required for local operation.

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

Domain modules own authentication, catalogue queries, auctions, carts, orders and AI.
Services own explicit transactions; PostgreSQL stores authoritative state. Python
follows concrete domain services rather than generic repository inheritance.
JWT cookies are HttpOnly, with Origin/CSRF validation for writes; logout revokes
existing tokens by incrementing the user's token version.

### Data model

```mermaid
erDiagram
 USERS ||--o{ BIDS : submits
 USERS ||--o| CARTS : owns
 USERS ||--o{ ORDERS : owns
 CATEGORIES ||--o{ PRODUCTS : groups
 PRODUCTS ||--o{ PRODUCT_IMAGES : illustrates
 PRODUCTS ||--o| AUCTIONS : lists
 PRODUCTS ||--o| PRODUCT_EMBEDDINGS : describes
 AUCTIONS ||--o{ BIDS : accepts
 AUCTIONS ||--o| ORDERS : allocates_winner
 CARTS ||--o{ CART_ITEMS : contains
 PRODUCTS ||--o{ CART_ITEMS : referenced_by
 ORDERS ||--|{ ORDER_ITEMS : snapshots
 PRODUCTS ||--o{ ORDER_ITEMS : purchased_as
```

Money uses PostgreSQL NUMERIC(12,2) and Python Decimal, crossing JSON as strings.
Orders snapshot titles, quantities and prices. Foreign keys and unique constraints
enforce ownership, one cart per buyer, one auction per product and unique winner
allocation. Checks enforce valid states, positive monetary values and at most one
auction unit. Indexes cover category, price, creation time, owner/history lookups and
open-auction deadlines. Timestamps are timezone-aware UTC, displayed in IST.

## Request flows

These sequence diagrams describe the current implementation. Browser API calls go
through nginx on the same origin; nginx forwards `/api/` to FastAPI. `BEGIN` through
`COMMIT` marks an explicit database transaction. Dates travel as UTC timestamps;
the browser displays them in IST.

### Catalogue discovery and category filters

```mermaid
sequenceDiagram
    actor Buyer
    participant UI as React Catalogue
    participant HTTP as API client and nginx
    participant API as Catalogue router
    participant DB as PostgreSQL
    Buyer->>UI: Open /catalogue?category=Furniture
    UI->>HTTP: GET /api/products?category=Furniture
    HTTP->>API: Forward query parameters
    API->>DB: Join products, categories and optional auctions
    Note over API,DB: Require stock greater than zero, auctions must be OPEN and unexpired
    API->>DB: Apply category, price, listing type, sorting and pagination
    DB-->>API: Matching rows and total count
    API->>DB: Read images, bid counts and server time
    API-->>HTTP: 200 with items, total and pagination
    HTTP-->>UI: JSON response
    alt Matching products exist
        UI-->>Buyer: Product grid
    else No available products match
        UI-->>Buyer: Empty state with filter controls
    end
```

An empty Furniture result can be correct even when Furniture rows exist: sold-out
fixed-price products and expired or closed auctions are excluded. Category matching
uses the stored name exactly. This ordinary query does not call an AI provider.

Code: [catalogue UI](frontend/src/pages/Discovery.tsx),
[HTTP client](frontend/src/lib/api.ts), [nginx](frontend/nginx.conf),
[catalogue queries](backend/app/catalogue/router.py).

### Session discovery, login and logout

```mermaid
sequenceDiagram
    actor User
    participant UI as React and session query
    participant API as Auth router and security dependencies
    participant DB as PostgreSQL
    alt No companion CSRF cookie
        UI-->>User: Guest navigation without requesting /auth/me
    else Companion cookie exists
        UI->>API: GET /api/auth/me with HttpOnly session cookie
        API->>API: Validate JWT signature and expiry
        API->>DB: Check user and token version
        alt Valid session
            API-->>UI: Public user profile
        else Expired, invalid or revoked session
            API-->>UI: 401
            UI->>UI: Cache anonymous state as null
        end
    end
    User->>UI: Submit login form
    UI->>API: POST /api/auth/login with allowed Origin
    Note over UI,API: Existing sessions also require the CSRF header to match its cookie
    API->>DB: Find user by normalized email
    API->>API: Verify Argon2 password hash
    API-->>UI: Profile and session/CSRF cookies, or 401 on invalid credentials
    opt Login succeeded
        UI->>UI: Invalidate session query and navigate home
        UI->>API: GET /api/auth/me to confirm session
    end
    opt User logs out
        UI->>API: POST /api/auth/logout with cookies and CSRF header
        API->>DB: Lock user, increment token version and commit
        API-->>UI: 204 and delete cookies
        UI->>UI: Set cached user to null
    end
```

The readable CSRF cookie is a frontend hint, never proof of authentication. Protected
endpoints validate the HttpOnly JWT and database token version independently. The
session query caches successful user/anonymous results for one minute; it does not
retry failures. Registration hashes the password, creates only a BUYER and issues
session cookies. Logout revokes existing tokens for that user across sessions.

Code: [session query](frontend/src/lib/session.ts), [auth UI](frontend/src/pages/Authentication.tsx),
[auth endpoints](backend/app/auth/router.py), [security](backend/app/core/security.py),
[CSRF middleware](backend/app/main.py).

### Manual bidding and competing requests

```mermaid
sequenceDiagram
    participant A as Buyer A
    participant B as Buyer B
    participant API as Auction router and service
    participant DB as PostgreSQL
    A->>API: POST bid with amount and Idempotency-Key
    API->>DB: BEGIN, SELECT auction FOR UPDATE
    DB-->>API: Auction lock acquired
    B->>DB: Competing request attempts the same auction lock
    Note over B,DB: Wait until A commits or rolls back
    API->>DB: Read clock_timestamp and existing request key
    alt Previously accepted key with same amount
        API->>DB: Finish transaction without another bid
        API-->>A: Original bid ID and latest snapshot
    else New request
        API->>API: Validate buyer, OPEN state, time window and minimum amount
        alt Invalid bid
            API->>DB: ROLLBACK
            API-->>A: 409 conflict, minimum/highest included for a low bid
        else Valid bid
            API->>DB: Insert bid, update highest bidder, amount and revision
            opt Valid bid in the final 120 seconds, including boundary
                API->>DB: Extend existing end_time by exactly 120 seconds
            end
            API->>DB: COMMIT
            API-->>A: Accepted bid ID and committed snapshot
        end
    end
    DB-->>B: Acquire lock and read latest auction state
    Note over B,DB: Revalidate against the new price and actual database time
```

Buyer B represents a second request using its own API/database session. Every bidder,
Buy Now checkout and closure worker uses the same auction row lock. Accepted amounts
also have a database uniqueness constraint. Idempotent retries are checked before
new-bid validation, so an accepted request can be retried after the deadline.

Code: [auction endpoints](backend/app/auctions/router.py),
[bid service](backend/app/auctions/service.py), [rules](backend/app/auctions/rules.py).

### Live auction updates and reconnects

```mermaid
sequenceDiagram
    participant UI as Product detail in each browser
    participant SSE as Auction SSE endpoint
    participant DB as PostgreSQL
    UI->>SSE: EventSource GET /api/auctions/{id}/events
    SSE->>DB: Read initial auction snapshot and masked history
    DB-->>SSE: Committed state and server timestamp
    SSE-->>UI: Full state event with revision
    loop Approximately every second while connected
        SSE->>DB: Read snapshot using a short-lived session
        DB-->>SSE: Current state, release connection
        alt Revision changed
            SSE-->>UI: Full state event
            UI->>UI: Update bid, history, deadline and winning status
        else No change
            SSE-->>UI: Heartbeat comment
        end
    end
    opt Connection interrupted
        UI->>SSE: EventSource automatically reconnects
        SSE-->>UI: Full current state, independent of missed events
    end
    Note over UI,DB: A separate GET query polls every 3 seconds as a fallback
```

This implementation polls PostgreSQL for snapshots; it does not use LISTEN/NOTIFY.
No pooled database connection is held for a browser's entire stream. The countdown
uses the server timestamp to account for client clock differences. Disconnect checks
stop the server loop; React closes EventSource on cleanup.

Code: [SSE and snapshot](backend/app/auctions/router.py),
[product detail and reconciliation](frontend/src/pages/ProductDetail.tsx),
[countdown](frontend/src/components/marketplace.tsx).

### Expiry, winner allocation and payment

```mermaid
sequenceDiagram
    participant W as Closure worker
    participant DB as PostgreSQL
    participant UI as Winner browser
    participant API as Orders API
    loop Approximately every second
        W->>DB: BEGIN, lock expired OPEN auctions FOR UPDATE SKIP LOCKED
        DB-->>W: Up to 50 available rows
        W->>DB: Recheck clock_timestamp after acquiring each lock
        alt Still expired with a highest bid meeting reserve
            W->>DB: Set SOLD, increment revision, lock product and set stock to zero
            W->>DB: Create unique PENDING_PAYMENT winner order and item
        else Still expired with no bids or reserve not met
            W->>DB: Set NO_SALE, increment revision
        else No longer expired
            W->>W: Skip auction
        end
        W->>DB: COMMIT
    end
    UI->>API: GET /api/orders for My Wins
    API->>DB: Read only this user's orders
    API-->>UI: Winner's pending order
    UI->>API: POST /api/orders/{id}/pay
    API->>DB: BEGIN, lock order belonging to current user
    alt Already paid
        API->>DB: Finish without changes
    else Mock payment declined
        API->>DB: ROLLBACK, keep pending order
    else Mock payment succeeds
        API->>DB: Set PAID, COMMIT
    end
    API-->>UI: Success or conflict response
```

Multiple workers skip rows already locked by another transaction. Terminal auction
states and unique winner-order constraints prevent repeated allocation. Restarting
the worker processes auctions that expired while it was offline. Winning stock is
allocated at closure; payment does not decrement it again.

Code: [closure worker](backend/app/workers/auctions.py),
[closure service](backend/app/auctions/service.py), [payment service](backend/app/orders/service.py),
[orders and wins UI](frontend/src/pages/Purchases.tsx).

### Cart checkout, stock and Buy Now

```mermaid
sequenceDiagram
    actor Buyer
    participant UI as Cart and checkout
    participant API as Cart and order services
    participant DB as PostgreSQL
    Buyer->>UI: Add product or change quantity
    UI->>API: PUT /api/cart/{product_id}
    API->>DB: Lock buyer, validate quantity and persist cart item
    API-->>UI: Saved without reserving stock or closing auction
    Buyer->>UI: Confirm mock payment
    UI->>API: POST /api/orders/checkout with Idempotency-Key
    API->>DB: BEGIN, lock buyer and check previous checkout key
    alt Key already completed
        API-->>UI: Existing order ID without purchasing again
    else New checkout
        API->>DB: Read cart, lock auction IDs ascending, then product IDs ascending
        API->>DB: Read database time after locks
        API->>API: Recheck stock, authoritative prices and Buy Now eligibility
        alt Unavailable listing or declined mock payment
            API->>DB: ROLLBACK
            API-->>UI: 409, cart, stock and orders remain unchanged
        else Valid purchase
            API->>DB: Create PAID order and item snapshots, decrement stock
            opt Includes auction with Buy Now
                API->>DB: Set auction SOLD and increment revision
            end
            API->>DB: Clear cart, COMMIT all changes together
            API-->>UI: Order ID
            UI-->>Buyer: Order confirmation
        end
    end
```

Consistent lock ordering reduces deadlock risk. A bid racing Buy Now must wait on
the same auction row and then revalidate; a completed sale prevents later bids.
Normal auction listings cannot be purchased through the cart. The payment operation
is a local simulation inside the transaction, with no external payment gateway.

Code: [cart endpoints](backend/app/cart/router.py), [checkout and payment service](backend/app/orders/service.py),
[order endpoints](backend/app/orders/router.py), [shopping UI](frontend/src/pages/Shopping.tsx).

### AI-assisted search and degradation

```mermaid
sequenceDiagram
    participant UI as Catalogue search
    participant API as Catalogue router
    participant LLM as Generation provider
    participant E as Embedding provider
    participant DB as PostgreSQL with pgvector
    UI->>API: GET /api/products?q=red leather sofa under 50k&smart=true
    API->>DB: Read allowed category names
    API->>LLM: Request structured SearchIntent JSON with schema
    LLM-->>API: Generated JSON or inference error
    API->>API: Validate with Pydantic, discard unknown category
    API->>E: Embed interpreted semantic query
    E-->>API: Vector or inference error
    alt Valid intent and compatible vector within timeout
        API->>DB: Apply deterministic filters and join matching model embeddings
        API->>DB: Order by cosine distance for default sort, paginate
        opt No matching embedded rows yet
            API->>DB: Retry keyword query with the same deterministic filters
            API->>API: Mark fallback
        end
    else Timeout, unavailable provider, invalid JSON or invalid vector
        API->>API: Restore original keyword query, mark fallback
        API->>DB: Keyword search with explicit URL filters
    end
    DB-->>API: Actual catalogue products only
    API-->>UI: Products, interpreted filters and ai_fallback flag
    UI->>UI: Show editable filter chips and fallback indicator when applicable
```

The LLM never generates SQL. Explicit URL filters take precedence over extracted
filters; explicit non-default sorting is preserved. Generation and embedding providers can
be configured independently. Ordinary keyword search remains available without AI.

Code: [search orchestration](backend/app/catalogue/router.py),
[validated intent](backend/app/ai/search/schemas.py), [provider implementations](backend/app/ai/providers/clients.py),
[search controls](frontend/src/pages/Discovery.tsx).

### Admin edits, embedding refresh and similar products

```mermaid
sequenceDiagram
    participant Admin as Admin browser
    participant API as Admin and catalogue routers
    participant DB as PostgreSQL with pgvector
    participant W as Embedding worker
    participant E as Embedding provider
    participant Buyer as Product detail browser
    Admin->>API: POST or PUT /api/admin/products with UTC auction times
    API->>API: Validate session, ADMIN role and product input
    API->>DB: BEGIN, lock existing auction, then product if editing
    API->>API: Reject edits after auction bidding or closure
    API->>DB: Save product, image and auction rules, invalidate old embedding
    API->>DB: COMMIT
    API-->>Admin: Saved product ID
    loop Backfill pass followed by a 30-second wait
        W->>DB: Read product content, category and previous fingerprint/model
        opt Embedding missing, stale or from another model
            W->>E: Embed title, description, category, specifications and tags
            E-->>W: Vector
            W->>DB: BEGIN, lock product and recheck source
            alt Source is unchanged
                W->>DB: Upsert vector, model identity and fingerprint, COMMIT
            else Product was edited during inference
                W->>DB: Finish without publishing stale vector
            end
        end
    end
    Buyer->>API: GET /api/products/{id}/similar
    API->>DB: Read source product and embedding
    alt Compatible source embedding exists
        API->>DB: Rank other available products with same-model vectors by cosine distance
    else No compatible source embedding
        API->>DB: Find other available products in the same category
    end
    DB-->>API: Up to four products, excluding the source product
    API-->>Buyer: Similar products
```

Embedding inference runs outside the write transaction. A failed backfill pass logs
the failure and retries after its wait; it does not block product saves or browsing.
If a compatible source embedding exists but no other embedded products qualify,
the current similarity endpoint returns an empty list. Admin wall-clock inputs use
IST and are converted to UTC before submission.

Code: [admin UI](frontend/src/pages/Administration.tsx), [admin persistence](backend/app/catalogue/admin.py),
[embedding worker](backend/app/workers/embeddings.py), [embedding refresh](backend/app/ai/embeddings/service.py),
[similar products](backend/app/catalogue/router.py).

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

## Demo workflow

[Watch or download the demo recording](artifacts/bidora-demo.mp4)
(5 minutes 40 seconds, 1080p, English captions, no narration). It shows real local AI,
two independent buyers, anti-sniping, checkout, timed closure and winner payment.

The initial seed is idempotent. Three unbid furniture auctions initially end in
3, 6 and 9 minutes. Model downloads do not delay marketplace startup, so reset the
unbid demo timers immediately before recording:

```sh
docker compose exec backend uv run python -m app.seed --reset-demo
```

The reset only touches tagged unbid, unsold auctions and preserves unrelated data.
It will not erase real accepted bids to recreate a timer. For a previously bid demo,
create another short auction in the admin page. Follow the [seven-minute demo script](docs/demo-script.md).

## Optional Docker debugging

Normal startup remains `docker compose up --build`; reviewers do not need Python,
uv, debugger extensions or a debug configuration. The explicitly named
`docker-compose.debug.yml` is not loaded automatically. Its separate image adds
the pinned `debugpy` dependency without adding it to the normal runtime image.

Start the full application with optional backend debugging enabled:

```sh
docker compose -f docker-compose.yml -f docker-compose.debug.yml up -d --build
```

Open the repository root in VS Code. Install Microsoft's **Python** and **Python
Debugger** extensions. In Run and Debug, select **Bidora: attach to Docker backend**
and press **F5**. The checked-in [.vscode/launch.json](.vscode/launch.json) maps local
`backend/` files to `/app` inside the container. The debugger port is published only
on `127.0.0.1:5678`; the website stays at **http://localhost:8080**. The backend starts
without waiting for attachment, using the usual migrations, seeding and persistent
signing key. Existing database/model volumes and the other services are reused.
Start the full stack with this command even after stopping a previous session;
adding `backend` at the end starts only that service and PostgreSQL, not the website.

To try a breakpoint:

1. Open [catalogue/admin.py](backend/app/catalogue/admin.py) and click the gutter
   beside the first executable line inside `list_products()`.
2. Attach the debugger, sign in as admin and open **Catalogue management**.
3. Inspect variables or hover over them when the request pauses. Use **F10** to
   step over, **F11** to step into and **F5** to continue. The browser request waits
   while paused. A breakpoint in a worker needs a separate worker debugger; this
   configuration attaches only to the HTTP backend.

Application source is bind-mounted from `backend/app` for debugging. Automatic reload
is intentionally disabled to keep a single process and stable breakpoint attachment.
After editing Python, stop the debugger, restart the backend and attach again:

```sh
docker compose -f docker-compose.yml -f docker-compose.debug.yml restart backend
```

Workers keep running and auction deadlines keep advancing while the backend is
paused; start with catalogue queries. A long pause can also make the backend health
check fail until execution resumes. The first debug image build downloads debugpy;
subsequent starts can reuse the built image offline.

To return to the ordinary runtime, stop the debugger and run:

```sh
docker compose up -d --build
```

This removes the backend's debug-port mapping and source mount without deleting data.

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
its remote execution has not been verified.

## AI, offline operation and limitations

The two selected AI features ran against real local inference: structured search
returned an INR ceiling of 50000 for “red leather sofa under 50k”, and all 36 products
received real embeddings. Similar-product retrieval returned actual stored products.
Stopping Ollama was tested: ordinary keyword search continued with a fallback indicator.
Initial language model load can exceed the default budget on slower CPUs; the UI
remains usable and the budget is configurable.

After image/model/dependency downloads and Docker builds, `docker compose up -d`
reuses local images and volumes. Fonts, photographs and browser code are bundled.
External-request-blocking browser tests verify storefront and locally bundled Swagger
assets. A cached-image restart on an internal Docker network with blocked internet
egress was verified; a complete machine-disconnected restart remains unverified.
Hosted operation needs internet.

Known trade-offs: exact vector scans suit this catalogue; SSE currently polls the DB;
orders have mock payments without shipping/tax/refund flows or payment-expiry policy;
photos are representative and some listings share category imagery; product galleries
support multiple stored images but the admin form currently selects one local image;
admin specifications use an editable JSON object. Proxy bidding and the optional
listing assistant are not implemented. Hosted inference is implemented but unverified
without credentials. The full scope/evidence checklist is in
[verification.md](docs/verification.md).

Generation and embeddings use separate Python Protocols. Product embeddings include
canonical title, description, category, specifications and tags. Source fingerprints
skip unchanged products; a locked source recheck prevents stale writes after edits.
Retrieval selects only matching provider/model identities and dimensions, so models
are never mixed. Missing vectors fall back to category recommendations. HTTPX uses
bounded retries and timeouts; the whole search has a configurable 10-second budget.
Cold model loading can exceed that budget, so warm inference before recording or
adjust AI_TIMEOUT_SECONDS after measuring. Keep hosted model identifiers distinct
when changing deployments so embeddings are regenerated.

The optional reproducible benchmark measures inference latency and schema validity:

```sh
docker compose exec backend uv run python -m app.ai.benchmark --runs 3
```

Hosted comparison runs only when HOSTED_API_KEY is configured. These measurements
do not substitute for checking semantic relevance; existing local observations are
in `docs/benchmark-local.json`.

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
| Frontend quality | Strict TS, ESLint, build and 30 desktop/mobile browser cases pass |
| CI | Configured; remote execution unverified |
| Offline operation | Storefront/Swagger assets and isolated-network container restart verified; physical disconnection unverified |
| Documentation and benchmark | Included; measured local results committed |
| Proxy bidding | Optional bonus intentionally omitted |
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
