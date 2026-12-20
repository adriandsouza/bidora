# Auction and stock concurrency

## Manual bid

1. Begin an explicit SQLAlchemy transaction with a fresh session.
2. Lock the auction row using SELECT FOR UPDATE.
3. Obtain PostgreSQL clock_timestamp() after acquiring the lock.
4. Look up the auction/bidder/request key; return the previous accepted bid on a
   same-amount retry, or conflict on a different amount.
5. Check buyer role, OPEN status and `start <= now < end`.
6. Validate starting price for the first bid, otherwise highest plus increment.
7. Insert history; update highest amount, bidder, revision and deadline.
8. Commit. Only now can snapshots reveal the changes.

The database's READ COMMITTED isolation and auction-row lock serialize competing
writers. No application-level mutex is used. Unique auction/amount and
auction/bidder/request-key constraints provide additional safeguards. Rejected low
bids return HTTP 409 with the latest highest bid and minimum valid amount. Idempotent
retries remain valid even after the auction subsequently closes.

Anti-sniping compares the post-lock database time to the current deadline. A
positive remaining duration <=120 seconds adds exactly 120 seconds to the existing
deadline. The mutation happens only after acceptance. The exact boundary is covered
by a deterministic rule test; time-window behavior also runs against PostgreSQL.

## Closure

The periodic worker selects expired OPEN rows in ascending ID order with FOR UPDATE
SKIP LOCKED, then rechecks time under lock. Workers can process disjoint batches.
No bids or reserve not met yields NO_SALE. A qualifying winner yields SOLD, stock
zero, a unique pending-payment order and a unique auction order item in one
transaction. A restart finds overdue rows. Bids independently enforce deadlines,
so worker delay never allows late acceptance. A repeated closure cannot create a
second winner allocation.

## Checkout

All cart mutations and checkout first lock the buyer row, providing per-buyer
serialization even before a cart exists. Checkout finds existing success by retry
key before reading the bag. It locks all involved auction IDs ascending, then all
product IDs ascending, to reduce deadlock risk. Eligibility, stock and current
prices are reread under those locks. Prices never come from the browser.

A hybrid auction is one unit. Buy Now can remain available after bidding begins,
but cannot succeed after the deadline or closure. A successful purchase changes
status to SOLD, decrements inventory and writes a paid order atomically. If a bid
wins the lock first, it commits before checkout reevaluates; if checkout wins first,
the bid sees SOLD and fails. The bid and purchase cannot allocate separate units.
Cart addition itself does not lock in stock or close the auction.

A declined mock checkout raises before persistent order/inventory mutation, and
exceptions roll back the whole transaction. Winner payments lock the owned order;
paid orders return success without another charge. Checkout and payment idempotency
are state transitions in PostgreSQL, not in-memory request caches. Real payment
providers would require an explicit durable payment attempt and reconciliation
policy; that is outside this mock-payment scope.

## Live state

Every SSE connection reads committed snapshots on a one-second cycle. Sessions and
pooled connections are released before the wait. Initial connection/reconnection
sends full current state, then revisions suppress duplicate full events. Heartbeats
maintain the connection, and disconnect/cancellation ends the generator. Fallback
polling runs every three seconds. Neither mechanism determines bid acceptance.
Server timestamps let the UI account for client clock skew.

This costs O(clients) database reads per second. PostgreSQL LISTEN/NOTIFY fanout is
the next optimization when justified by measured load; it should remain a wake-up
signal, with full database state as the recovery source.

## Evidence

The suite includes 20 independent-session simultaneous identical bids and 20
concurrent HTTP POSTs: exactly one accepted bid and one row persist. It also checks
concurrent different amounts, retries, anti-sniping, reserve/no-bid closure,
concurrent workers, bid versus expiry, bid versus Buy Now, fixed-stock purchases,
failed payment rollback, checkout retries, authorization and buyer isolation.
Browser tests use separate buyer contexts and show committed updates without reload.
These are correctness checks, not production throughput or load benchmarks.
