# Verification record

Final local verification on 2026-12-20:

- Python 3.12 in the isolated Docker test stack: 33 tests passed in 3.43s using
  real PostgreSQL/pgvector; Ruff lint and format checks passed for 52 Python files.
- This includes 20 independent-session identical bids and 20 concurrent HTTP bids,
  each verifying one accepted result and one persisted row.
- React strict TypeScript check, ESLint and production build passed.
- Eight Playwright cases passed: discovery, two-browser bidding, declined/successful
  checkout and external-asset blocking, each on desktop and mobile. Live bidding
  fixtures are created through the protected admin API, independently of seed timers.
- All application images built, fresh migrations ran and 36 products seeded.
- All 36 real Ollama embeddings were stored. Real structured search returned
  max_price=50000 with no fallback; similar-product retrieval returned stored products.
- Ollama was stopped deliberately: keyword search returned fallback=true and a result.
- Actual one-run-per-query local inference timings are in benchmark-local.json;
  they are small-sample observations, not representative performance claims.

Unverified: hosted inference/comparative benchmarks without a supplied key, remote
GitHub Actions execution, and a full computer-disconnected restart. Photos/fonts
are bundled; browser external-request blocking is covered by the offline-assets case.
Proxy bidding and seller listing assistance are optional and not implemented.

Reproducible isolated backend verification (Docker only):

```sh
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
docker compose -f docker-compose.test.yml down -v
```

The second command deletes only the dedicated disposable test project's data.

Final browser suite: 8 passed in 10.2s. TypeScript and ESLint were rerun successfully.
Compose startup, health, migration 0002 and 36 seeded embeddings were checked again
after the environment restart. Browser tests create additional demonstration listings
and consume stock; the seed itself still contains 36 products. No remote was pushed.

## Backend address change regression — 2026-12-20

A recreated backend received a new Docker address while nginx retained the old
address, causing HTTP 502 catalogue requests. The nginx upstream now uses Docker's
DNS resolver with a five-second refresh and a shared upstream zone. Verified by
reserving the old backend IP and recreating the backend at a different IP: catalogue
requests through the unchanged frontend returned HTTP 200 again.

Frontend 5xx errors now explain temporary service unavailability, expose a retry
action and omit unfinished counts/false empty results. The expanded browser suite
passed all 10 desktop/mobile cases, including recovery from an injected HTTP 502.
TypeScript production build and ESLint passed. No backend business logic changed.

## Simplicity and dependency cleanup — 2026-12-21

Removed the duplicate benchmark entrypoint, one-time image download scripts, unused
recommendations package, unused session dependency and completed implementation plan.
Removed unused tailwind-merge, eslint-plugin-react-refresh and psycopg-pool packages;
regenerated both dependency lockfiles. Runtime benchmarking remains available as
`python -m app.ai.benchmark`, and all catalogue images remain bundled locally.

Centralized admin field lists and embedding source serialization, removed recursive
search fallback and duplicate frontend refresh/filter logic. Admin edit responses
now serialize monetary fields consistently as strings. Two PostgreSQL regression
tests cover admin field round-trips and filter-preserving fallback during backfill.

Executed: 35 backend tests passed (4.36s); 10 desktop/mobile Playwright cases passed
(15.5s); Ruff lint/format, strict TypeScript production build, ESLint and Docker builds
passed. CI actions now declare native Node 24 runtimes; remote workflow execution
remains to be checked on GitHub after these commits are pushed.

## Node.js 24 upgrade — 2026-12-21

Frontend Docker builds now use node:24-bookworm-slim. `.nvmrc` selects Node 24,
CI reads that file, package engines require 24.x, and Node 24 type definitions are
pinned in the lockfile. Playwright was upgraded to 1.66.1 after the previous version
hung during test discovery on Node 24; matching Chromium binaries were installed.

Verified on Node 24.24.0: strict TypeScript checking, ESLint, production build,
frozen-lockfile Docker image build and all 10 desktop/mobile browser tests passed
(12.2s). The Python backend was unchanged. Remote CI requires a new GitHub run.

## Conservative support-policy updates — 2026-12-21

Retained Node 24 LTS, security-supported Python 3.12 and supported PostgreSQL 17.
Updated the identified unsupported/legacy components to Vite 6.4.6 (supported
security-maintenance branch), ESLint 10.17.0 with compatible TypeScript/React lint
plugins, nginx 1.30.9 stable and SQLAlchemy 2.0.59 maintenance. This is not a claim
that every library has LTS: remaining dependencies retain tested stable pins and
must be reviewed individually for security updates. Sources and boundaries are in
README's support policy.

New React lint checks prompted removal of redundant state/effect synchronization;
clock-skew handling remains anchored to the server timestamp. No lint checks were
disabled. Executed: 35 PostgreSQL backend tests passed (4.44s); 10 desktop/mobile
browser tests passed (12.2s); TypeScript, lint, production build and Docker builds
passed. Confirmed the deployed nginx binary reports 1.30.9. No PostgreSQL major
upgrade or database-volume migration was performed.


## Light/dark theme and storefront redesign — 2026-12-21

Added a keyboard-accessible header toggle, system-aware initial appearance and
local preference persistence with initialization before the first paint. Shared CSS
color variables cover navigation, product cards, inputs, tables, errors, auction
states and purchase pages. Local fonts and product photography remain unchanged.
The homepage now highlights available fixed-price listings and includes category
navigation; live auctions remain accessible from navigation and catalogue filters.

Executed: 14 Playwright cases passed on desktop/mobile (15.5s), including persistence
across reload/navigation, keyboard activation, dark-page overflow checks, bidding
between light/dark browser contexts and declined/successful dark checkout. Strict
TypeScript, ESLint, production build and frontend Docker image build passed.
Inspected real light/dark screenshots; refreshed all four captures in screenshots/.
No backend or database business logic was changed, so the backend suite was not rerun.

The discovery test now selects a category with available stock instead of assuming
Furniture always has inventory. Browser tests still consume demo inventory and
create auction fixtures, as documented in the README.

## Indian date formatting and auction scheduling — 2026-12-21

Displayed dates now use dd-mm-yyyy, HH:mm IST. Admin inputs explicitly accept
Indian wall-clock time and convert with UTC+05:30, independent of the device
timezone. Invalid calendar dates and times are rejected before submission.

Executed: four focused Playwright cases passed across desktop/mobile (2.0s),
covering UTC year/day boundaries, leap days, invalid dates/times and the admin
form submission payload from a browser set to America/New_York. The admin write
was intercepted to inspect UTC values without creating demo inventory; this is
not a database persistence test. Strict TypeScript, ESLint, production build and
Docker frontend build passed; the updated frontend is running locally. Backend
logic was unchanged, so its suite was not rerun.


## Guest session checks and README sequence diagrams — 2026-12-21

The session query skips /auth/me when the readable companion CSRF cookie is absent.
That cookie is only a frontend hint; backend authorization remains authoritative.
An HTTP 401 from a session check becomes cached anonymous state rather than a failed
query that refetches on focus or mount. User and anonymous results stay fresh for
one minute. API errors now retain their HTTP status so only 401 is handled this way;
service and network failures remain errors.

Executed: all 24 Playwright desktop/mobile cases passed (18.8s), including six new
session cases covering zero guest identity requests, cached expired-session handling,
login refresh and logout/reload. Existing live bidding, checkout, dates, theme and
responsive cases also passed. Strict TypeScript, ESLint, production build and Docker
frontend build passed. The rebuilt frontend is running locally. Backend behavior
was unchanged, so its suite was not rerun. Incidental screenshot changes from demo
inventory were discarded.

Added eight implementation-based Mermaid sequence diagrams to README, covering
catalogue filtering, authentication, bidding, SSE, closure/payment, checkout, AI
search and admin/embedding/recommendation flows. All nine README Mermaid blocks
(including the existing architecture diagram) parsed successfully with Mermaid 11.
Validated README relative file links and balanced code fences. Parser dependencies
were installed only in a temporary container directory, not added to the project.
