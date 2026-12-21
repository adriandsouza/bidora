# Testing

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

See [test results and limitations](verification.md). GitHub Actions runs the
checks in CI; remote execution has not been verified.
