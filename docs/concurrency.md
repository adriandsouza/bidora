# Concurrency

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

## Transaction flows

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

Code: [auction endpoints](../backend/app/auctions/router.py),
[bid service](../backend/app/auctions/service.py), [rules](../backend/app/auctions/rules.py).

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

Code: [SSE and snapshot](../backend/app/auctions/router.py),
[product detail and reconciliation](../frontend/src/pages/ProductDetail.tsx),
[countdown](../frontend/src/components/marketplace.tsx).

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

Code: [closure worker](../backend/app/workers/auctions.py),
[closure service](../backend/app/auctions/service.py), [payment service](../backend/app/orders/service.py),
[orders and wins UI](../frontend/src/pages/Purchases.tsx).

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

Code: [cart endpoints](../backend/app/cart/router.py), [checkout and payment service](../backend/app/orders/service.py),
[order endpoints](../backend/app/orders/router.py), [shopping UI](../frontend/src/pages/Shopping.tsx).
