# Submission verification

Reviewed on 21 December 2026 against the supplied original “Full-Stack Take-Home:
Catalogue + Bidding Marketplace with AI” brief. Required core functionality is
implemented. The captioned recording is included; publishing the latest repository
and checking remote CI remain submission steps. Optional bonuses are distinguished
from required features below.

## Executed checks

| Check | Actual result |
|---|---|
| Isolated PostgreSQL backend suite | **39 passed in 5.06s**; Ruff lint and formatting passed |
| Desktop/mobile Playwright suite | **30 passed in 21.6s** |
| Strict TypeScript, ESLint, production build | Passed |
| Normal Docker Compose build/start | Passed; frontend/backend/worker/embeddings images built |
| Fresh database initialization | 6 categories/36 seed products; empty-database migrations through `0002` tested separately |
| Seed distribution/idempotency | 12 listings of each type; repeat seeding preserved existing records |
| Model initializer and embedding backfill | Cached models found; 36 initial products received real embeddings |
| Real structured search | Warm request interpreted Furniture and max_price 50000, without fallback |
| Real similar products | pgvector returned other available catalogue products, excluding the source |
| Ollama unavailable | Smart search fell back; ordinary catalogue remained usable; readiness became false |
| Container offline restart | Cached-image restart on an internal Docker network passed; internet egress blocked |
| Live closure worker | Allocated exactly one pending winner order; late bid rejected; repeat payment safe |
| Optional debugging | Real debug adapter attachment, mapped breakpoint, variable inspection and resume verified |
| Frontend dependency audit | `pnpm audit`: no known vulnerabilities in production or development dependencies |
| Python runtime dependency audit | `pip-audit`: no known vulnerabilities in exported runtime dependencies |
| Secrets/documentation checks | High-confidence secret patterns, relative file links, code fences and Mermaid checked |
| Normal HTTP smoke check | `/admin`, `/api/health`, `/docs` and local Swagger JS/CSS returned HTTP 200 |

The backend suite uses PostgreSQL, not SQLite or transaction mocks. It includes
20 coordinated independent-session bids and 20 concurrent HTTP bids, checking both
responses and persisted state. Increment/deadline validation, retries, anti-sniping,
reserve outcomes, workers, bid/closure and bid/Buy Now races, stock races, checkout,
authorization, isolation and AI failure handling are covered. The exact 120-second
anti-sniping boundary is checked deterministically in the pure rule tests.

Browser tests include two independent buyer contexts, committed live bid updates,
failed/successful checkout, guest/session behavior, cross-account cache isolation,
IST scheduling from a non-Indian timezone, themes, mobile layouts and locally served
API documentation. Screenshot files are actual captures inspected during the review.

## Fixes and cleanup in this review

- Reject empty CSRF cookie/header pairs for authenticated writes; regression checked.
- Clear cached buyer data at login/logout to prevent another account seeing stale
  orders while its own response is pending. Added a browser regression test.
- Preserve paise in price display. Order line totals now come from backend Decimal
  arithmetic; a checkout test verifies 0.10 × 3 remains exactly 0.30.
- Show the empty state when My Wins has no matching auction orders.
- Replace vulnerable dependency versions, update both lockfiles, rerun tests/audits.
- Bundle Swagger UI assets/licenses locally and remove unused ReDoc/CDN integration.
- Keep architecture, data model, concurrency and AI explanations in README; remove
  duplicate reference/study documents and consolidate repeated verification notes.
- Remove unused proxy-storage scaffolding: the original brief makes proxy bidding
  optional and does not require its storage without a working engine.
- Fix the PostgreSQL first-start health-check race: wait for TCP readiness instead
  of the temporary initialization server in Compose, test Compose and CI.
- Show the won item title and an explicit Pay Now action in My Wins. Use the order
  item snapshot in one joined query, preserving buyer isolation and historical titles.
- Preserve optional debugging. Remove the optional admin stock-filter exercise
  at the user's request; Catalogue management shows all products.

## Verification scope and limitations

The fresh-stack check used separate database/signing-key volumes, port 18080 and a
disposable Compose project; existing user data was not reset. It reused the downloaded
model volume. Model initialization skipped already-downloaded models; initial model
network downloads were not repeated in this round.

A cold model exceeded the default 10-second search budget and correctly fell back.
A subsequent warm API query completed in 6.16s with validated filters; a separate
provider probe completed in 6.89s. These are individual observations, not performance
benchmarks. Historical measured benchmark output remains in benchmark-local.json.

Offline verification restarted containers with `--pull never` on an internal network,
confirmed outbound internet was blocked, and exercised application/API routes from an
internal client. Local assets and Swagger were also checked with external browser
requests blocked. This is not a full physically disconnected computer/daemon restart.

The live-worker fixture alone had its deadline advanced in the disposable database,
so expiry could be checked without waiting minutes; the real worker created the order.
The debug adapter was exercised programmatically; VS Code GUI interaction itself was
not automated. No hosted credentials were supplied and remote GitHub Actions runs
were not observed. Dependency audits and pattern scans are not a penetration test or
a guarantee against unknown vulnerabilities; bundled Swagger assets are recorded
separately with their upstream licenses.

Proxy bidding and the optional listing assistant are omitted. No unused proxy
configuration table, endpoints or automatic bid resolution remain. Other trade-offs:
mock payments, no pending-payment expiry/refunds/shipping, representative photography,
single-image selection in admin, category-only recommendation fallback, and database
snapshot polling for SSE rather than LISTEN/NOTIFY.

## Reproduce

From the repository root, with Docker:

```sh
docker compose up --build
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
```

With the documented Node.js 24/pnpm setup, while the app is running:

```sh
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend typecheck
pnpm --dir frontend lint
pnpm --dir frontend build
pnpm --dir frontend exec playwright install --with-deps chromium
PLAYWRIGHT_BASE_URL=http://localhost:8080 pnpm --dir frontend test:e2e
pnpm --dir frontend audit
```

Browser tests consume development stock and add bid fixtures; use disposable demo data.
The test Compose project is separate from marketplace data. Its volumes can be deleted
with `docker compose -f docker-compose.test.yml down -v`.

## Before submission

- Publish the latest commits and review the original-brief deliverables below.
- Watch the included captioned MP4 before sharing it with the evaluator.
- Record the seven-minute demo after resetting eligible unbid timers with the README
  command; sold-out fixed-price demo stock must be replenished through admin if needed.
- Hosted inference and its comparative benchmark can be checked when credentials exist.
- Inspect a real remote CI run after publishing the repository yourself.


## Original brief coverage

| Requirement | Coverage |
|---|---|
| Catalogue search/category/sorts, product details, listing types | Implemented |
| At least 30 products / 4 categories | 36 products / 6 categories |
| Signup/login and buyer/admin roles | Implemented and authorization tested |
| Admin product and auction configuration | Implemented; unsafe auction edits rejected |
| Bid increment, closure, reserve, anti-sniping and masked history | Implemented and tested |
| Simultaneous equal bids cannot both succeed | PostgreSQL lock/uniqueness; 20-way service and HTTP tests |
| Updates within two seconds and countdown | One-second SSE snapshots; two-browser tests |
| My Wins and Pay Now | Item title and payment navigation; idempotent mock payment |
| Cart, Buy Now, orders and stock | Implemented; checkout and stock races tested |
| Two real visible AI features | Structured/semantic search and embedding recommendations |
| Provider configuration, validation and failure fallback | Implemented; local inference and fallback exercised |
| One-command startup, real DB, mobile UI and bid tests | Verified locally |
| README / architecture / data model / trade-offs / next week | Included |
| Seed: three test users, three auctions within ten minutes | Implemented; development timer-reset command included |
| Git repository with genuine incremental history | Present; final recording added as a separate milestone |
| 5–8 minute screen recording | [Included MP4](../artifacts/bidora-demo.mp4): 5m 40s, 1080p, captioned without narration |
| Local LLM / Docker / offline bonus | Implemented; cached-image isolated-network restart checked |
| Local-versus-hosted comparison bonus | Script included; hosted results unverified without credentials |
| Proxy bidding / hosted-demo bonuses | Intentionally omitted |
