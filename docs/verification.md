# Tests and verification

| Check | Result |
|---|---|
| PostgreSQL backend suite | 39 tests passed; Ruff lint and formatting passed |
| Desktop/mobile Playwright suite | 30 tests passed |
| TypeScript, ESLint and production build | Passed |
| Docker Compose startup | Passed, including a fresh database and migrations |
| Seed data | 36 products, 6 categories, 3 accounts and short demo auctions |
| Concurrent bidding | 20 simultaneous service bids and 20 HTTP bids each accepted exactly one identical bid |
| Live bidding | Two independent buyer contexts received committed updates |
| Checkout and closure | Stock races, payment rollback, winner allocation and retries checked |
| AI | Real local structured search, pgvector recommendations and unavailable-model fallback checked |
| Offline operation | Cached-image restart on an internal Docker network and blocked external asset requests checked |
| Dependency audits | No known vulnerabilities reported by pnpm audit or the Python runtime dependency audit |
| Secret checks | High-confidence pattern scans found no keys in tracked files or Git history |

The [demo recording](../artifacts/bidora-demo.mp4) covers marketplace flows,
including local inference, two buyers, anti-sniping, checkout and timed winner payment.

Backend tests use real PostgreSQL sessions and verify persisted state. Coverage includes
bid increments, lifecycle/deadline checks, idempotency, anti-sniping, reserve outcomes,
concurrent workers, bid/closure and bid/Buy Now races, stock consistency, authorization
and buyer isolation. Exact timing boundaries are also tested deterministically as rules.

Browser tests cover live updates, checkout, guest sessions, account-cache isolation,
IST scheduling, light/dark themes, mobile layouts, My Wins and locally served API docs.

## Run the checks

From the repository root:

```sh
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
```

With the application running and the documented Node/pnpm environment:

```sh
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend typecheck
pnpm --dir frontend lint
pnpm --dir frontend build
pnpm --dir frontend exec playwright install --with-deps chromium
PLAYWRIGHT_BASE_URL=http://localhost:8080 pnpm --dir frontend test:e2e
pnpm --dir frontend audit
```

Browser tests create bid fixtures and consume development inventory. The backend test
Compose project uses its own disposable database. Remove only that test stack with:

```sh
docker compose -f docker-compose.test.yml down -v
```

## Scope and limits

- Startup checks used separate database/signing-key volumes and existing model files.
- Offline checks isolated container networking; a physically disconnected machine
  restart was not performed.
- A cold model exceeded the default 10-second budget and fell back. A warm search
  completed in 6.16s; a separate provider probe took 6.89s. These individual observations
  are individual measurements. Earlier benchmark results are in
  [benchmark-local.json](benchmark-local.json).
- Some expiry fixtures advance their deadlines to test the worker without waiting;
  the included recording also demonstrates an actual timed closure.
- Hosted-provider inference and remote GitHub Actions execution remain unverified.
- Debug adapter attachment was checked programmatically; VS Code GUI interaction
  was not automated.
- Dependency audits and pattern scans do not cover unknown vulnerabilities.

Architecture, implementation trade-offs and omitted optional features are documented
in the [README](../README.md).
