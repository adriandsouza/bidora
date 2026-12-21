# Architecture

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

Code: [catalogue UI](../frontend/src/pages/Discovery.tsx),
[HTTP client](../frontend/src/lib/api.ts), [nginx](../frontend/nginx.conf),
[catalogue queries](../backend/app/catalogue/router.py).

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

Code: [session query](../frontend/src/lib/session.ts), [auth UI](../frontend/src/pages/Authentication.tsx),
[auth endpoints](../backend/app/auth/router.py), [security](../backend/app/core/security.py),
[CSRF middleware](../backend/app/main.py).
