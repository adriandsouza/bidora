# Interview preparation for a Node.js backend engineer

## Module map and technology choices

Auth validates account input, hashes passwords with Argon2 and issues expiring
HttpOnly JWT cookies. Users stores roles and token versions. Catalogue owns product
metadata, filtering and protected admin editing. Auctions serializes changes to a
listing. Cart stores intent; Orders allocates authoritative inventory and snapshots
prices. AI isolates external HTTP inference and vector storage. Workers perform
recoverable periodic database work independently of HTTP serving.

FastAPI supplies typed request validation, dependency injection and OpenAPI. Pydantic
v2 validates both user input and LLM output; settings come from the environment.
SQLAlchemy 2 provides explicit async SQL expressions and transactions. psycopg 3
connects asynchronously to PostgreSQL. Alembic tracks frozen schema evolution. uv
and pnpm lock dependencies. React Query tracks server cache and reconciles live
auction state; React Router maps pages. RHF and Zod provide account form feedback.
Tailwind utilities and local CSS implement the design; Radix/CVA supply the shared
button primitive. PostgreSQL also supplies vector retrieval, avoiding a second DB.

## Transactions, sessions and locks

A SQLAlchemy AsyncSession is a unit of database work with an identity map. It is
not thread/task-safe: each request or concurrent attempt uses its own session.
`async with session.begin()` commits on success and rolls back on exceptions.
The session lazily checks out a pooled connection when needed and releases it when
the transaction/session ends. `expire_on_commit=False` permits reading committed
attributes after commit without accidental asynchronous IO. Explicit queries avoid
implicit relationship loading and N+1 patterns.

READ COMMITTED is sufficient because all auction writers lock the same row. A
contender waits and then reads the latest version; its timestamp is obtained after
waiting. Transaction-start `now()` would be stale after a long lock wait, so eligibility
uses `clock_timestamp()`. The deadline comparison is exclusive. Duplicate accepted
prices have a unique constraint, and retried requests have scoped idempotency keys.

Why not an in-process mutex? It would not coordinate multiple workers, replicas or
restarts. Why not SERIALIZABLE everywhere? It adds retries and broader contention
without removing the need to express domain invariants. Why locks instead of only
an atomic update? Locks make the bid, history, deadline and allocation transition
readable as one decision. Conditional updates would be a reasonable alternative for
simple fixed stock. Lock ordering remains essential: user/cart coordination, all
auction IDs ascending, then all product IDs ascending. Closure uses SKIP LOCKED to
allow workers to claim different work; unique allocation constraints add protection.

A bid after expiry must fail even if the worker is delayed. Worker execution is
not the definition of the bidding deadline. A Buy Now operation locks that same
row and closes it in the checkout transaction. Either a bid commits first and the
purchase follows the documented still-available Buy Now policy, or the purchase
commits first and subsequent bids fail. They cannot both allocate stock.

## Dependency injection and asynchronous execution

`Depends(current_user)` asks FastAPI to resolve and validate the authenticated user
before a route runs. `Depends(admin)` builds on it and checks the database role.
Dependencies form a request-scoped graph, can be overridden for focused tests and
keep authorization out of business code. Transactional services still validate
business eligibility and receive a fresh session explicitly.

Like Node.js, async Python uses an event loop to interleave IO-bound work. Python
coroutines run when awaited or scheduled; creating a coroutine alone does not start
it as a JavaScript Promise executor does. CPU-heavy work does not become parallel
merely by adding async. Model inference lives in Ollama, outside the API process.
Argon2 calls are currently synchronous and could be moved to a bounded thread pool
under higher authentication traffic. Do not share a database session across
`asyncio.gather` tasks.

## SSE and time

EventSource opens a unidirectional HTTP stream and reconnects automatically. The
server sends named state events containing full committed snapshots and revisions.
A reconnect always receives current state, so missed events do not cause divergence.
The browser also polls as a fallback. The implementation releases DB connections
between reads. Slow or disconnected clients terminate with their request task.
The countdown estimates clock skew from server_time; the server remains authoritative.
SSE fits this workflow because bids use REST and updates only need server-to-browser
traffic. WebSockets would require more protocol and connection lifecycle machinery.

## AI and vectors

An embedding is a model-dependent vector. Cosine distance compares vector direction,
so smaller values indicate similar content. SQL filters decide availability, category
and price before results reach users. At 36 products an exact pgvector scan is
simpler than maintaining HNSW. Larger catalogues should benchmark HNSW recall,
latency, filter selectivity and memory before adopting it.

LLM responses are untrusted data. JSON Schema constrains generation; Pydantic validates
it again. Unknown categories cannot become SQL identifiers. Timeouts, malformed JSON
and offline models trigger keyword fallback. Similar products use database records,
never invented titles. Source fingerprints skip unchanged embeddings, while model
identity prevents comparing incompatible spaces. The worker rechecks source content
under lock before publishing. Hosted implementations are adapter boundaries, not
claims that every OpenAI-compatible provider supports identical schema options.

## Likely questions

**What happens if the API crashes just after commit?** The bid remains persisted.
A retry with the same key returns its accepted bid ID. SSE reconciliation sees the
committed state independently of whether the HTTP response arrived.

**Can the closing worker allocate a winner twice?** All contenders lock the auction,
recheck state and transition once. Unique auction references prevent a second order.

**What if a model takes 40 seconds?** The search budget expires and normal search
continues. Backfill can retry later. Model loading never gates marketplace startup.

**Can a buyer promote themselves?** Registration forbids extra fields and hardcodes
BUYER. Server role dependencies read the current stored role. No promotion endpoint
is public.

**How would this scale?** Add API replicas, retain PostgreSQL locking, use bounded
LISTEN/NOTIFY fanout for SSE and index based on real queries. Run embedding work in
bounded batches with claim rows if one worker becomes insufficient. Introduce queues
only when required by measured throughput and retry semantics.

**What would you improve with a week?** Finish broader browser authorization and
admin tests; add bounded login throttling and thread-pool password work, production
HTTPS/secrets hardening, full request tracing, richer product image management,
semantic relevance evaluation, explicit sale reasons, and payment timeout/cancellation
policies. Add proxy bidding only after specifying its deterministic tie semantics.
