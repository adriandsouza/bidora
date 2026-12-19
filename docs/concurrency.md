# Current auction transaction design

Each manual bid owns a fresh async session and an explicit transaction. It locks the
auction row, reads `clock_timestamp()` after acquiring the lock, checks an existing
idempotency key, validates buyer role and auction eligibility, then validates price.
The first bid may equal the starting price; subsequent bids require the configured
increment. Accepted bids and auction state commit together. A unique auction/amount
constraint adds a database safeguard. Reusing a key with a different amount conflicts.

At the exact 120-second boundary, or within it, an accepted bid adds exactly 120
seconds to the previous deadline. Rejected bids mutate nothing. Eligibility uses an
exclusive end: `now >= end_time` always rejects, regardless of worker delay.

The closure worker selects expired open rows with `FOR UPDATE SKIP LOCKED`, rechecks
wall-clock time under the lock and transitions to SOLD or NO_SALE. A sale locks the
product and writes one pending-payment order. Unique auction references on orders
and order items prevent duplicate allocation. A restart finds overdue open rows again.

SSE reads committed snapshots every second. Each read returns its database connection
before sleeping. Reconnecting clients receive full state irrespective of Last-Event-ID.
This is intentionally simple but incurs one database read cycle per connected client
per second. LISTEN/NOTIFY fanout would reduce that cost at larger scale. The current
implementation has not been load-tested or browser-tested.

Buy Now and multi-product checkout are not yet implemented. They must acquire auction
locks in ascending order before product locks in ascending order, and use the same
auction validation as bids and closure. Never implement a separate stock-only path
for auction purchases. Failed mock payment must roll back all inventory and order writes.

Ten rule tests pass. Database serialization, closure races, winner allocation and
transaction rollback remain unverified. The provided integration test coordinates
20 independent sessions and checks both accepted results and persisted state; it
cannot substitute for the rest of the required integration matrix.
