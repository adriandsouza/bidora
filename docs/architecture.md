# Architecture and decisions

Bidora is a modular monolith: FastAPI HTTP routes call domain services, which own
explicit SQLAlchemy transactions. PostgreSQL stores all authoritative state. React
uses TanStack Query for server state, React Router for navigation, React Hook Form
and Zod for account forms, and a local shadcn-style Radix/CVA button component.
Domain SQL stays close to the service that needs it; a generic repository layer
would obscure lock order and add little value here.

```mermaid
flowchart LR
  Browser[React browser] --> Nginx[nginx: static assets and API proxy]
  Nginx --> API[FastAPI modular monolith]
  API --> PG[(PostgreSQL + pgvector)]
  API --> AI[Ollama or hosted HTTP provider]
  Closure[Closure worker: 1s] --> PG
  Embeddings[Embedding worker: 30s] --> PG
  Embeddings --> AI
  Init[Idempotent model initializer] --> AI
```

Auth owns identities, Argon2 passwords and expiring JWT cookies. Tokens contain a
user version; logout increments it, revoking all active sessions for that user.
Registration has no role field and always creates BUYER accounts. Authorization
loads the current database role. Cookie authentication uses SameSite=Lax,
HttpOnly for the session, explicit Origin validation, and double-submit CSRF tokens.
Set COOKIE_SECURE=true behind HTTPS. Default accounts are local demonstration data.

Catalogue owns product descriptions, specifications and local images. Public
serializers explicitly whitelist fields; they never return reserve prices or
password hashes. Admin editing uses the same auction-before-product lock order as
checkout. For clarity and safety, all auction-listing edits are rejected after the
first bid or any closure. Listing type cannot be changed after creation.

Auctions owns bids and lifecycle transitions. Orders owns stock allocation and
payment state. Carts persist purchase intent and never reserve inventory. AI owns
structured extraction and embeddings, without authority to write SQL or invent
catalogue entries.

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

Money is NUMERIC(12,2) in PostgreSQL and Decimal in Python. Amounts cross JSON as
strings; JavaScript numeric formatting never determines charge amounts. Orders
snapshot product title, quantity and authoritative price. Currency defaults to INR.
Timestamps are timezone-aware UTC; display uses Asia/Kolkata.

Indexes follow access patterns: category, price, created time, per-user bids/orders,
per-auction bids, cart owner and a partial open-auction deadline index. Unique
constraints enforce one cart per user, one auction per product, one accepted bid per
auction/amount, one bid retry key per bidder/auction and one allocation per auction.
Checks enforce positive prices/increments, valid states/deadlines and at most one
unit of an auction listing. pgvector uses exact cosine scans for 36 records; an
approximate index would be unnecessary and harder to operate.

SSE trades bidirectional messaging for ordinary HTTP and browser reconnect support.
Bids travel over POST. State snapshots reconcile from the database once per second;
no database connection is held during the wait. This is deployment-independent and
reliable, but costs O(connected browsers) reads. LISTEN/NOTIFY with per-process fanout
is a sensible next step when measured demand warrants it.

Deployment runs separate auction and embedding worker processes from the same code
and image. There is no distributed application lock, broker or cache. Model loading
and backfill never gate marketplace availability. nginx bundles fonts and photos;
there are no runtime CDNs. Images are representative demonstration photographs,
not claims about manufacturer-specific stock.
