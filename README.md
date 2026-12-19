# Bidora — implementation in progress

Bidora is intended to be an INR marketplace with fixed-price purchases and live auctions.
**This repository is incomplete and is not submission-ready.** Development was blocked
by unavailable Docker access and Python dependency downloads in the execution environment.

## Current implementation

- Python 3.12 dependency manifest with pinned direct dependencies.
- SQLAlchemy async PostgreSQL models for users, categories, products, images,
  auctions, bids, orders and order items; initial Alembic migration.
- Buyer registration, Argon2 hashing, JWT cookies, session revocation, CSRF origin
  and double-submit checks, and an admin authorization dependency.
- Transactional manual bidding using `SELECT FOR UPDATE`, database time after locking,
  minimum increments, unique accepted amounts, idempotency keys and anti-sniping.
- Idempotent auction closure with `SKIP LOCKED`, reserve evaluation and pending winner orders.
- Public masked bid history and SSE using one-second PostgreSQL snapshot reconciliation.
- Ten executable rule tests; an **unexecuted** 20-session PostgreSQL concurrency test.

## Actual verification

On 2026-12-19:

```text
PYTHONPATH=backend python3 -m unittest discover -s backend/tests/unit -v
Ran 10 tests — OK
python3 -m compileall -q backend
Passed syntax compilation (host Python 3.14; Python 3.12 runtime unverified)
python3 -m pytest backend/tests/integration -q
Blocked: No module named pytest
```

Docker returned permission denied connecting to `/var/run/docker.sock`. PyPI
requests failed DNS resolution. No database migration, HTTP application startup,
concurrency test, container build or inference was verified. No benchmark results
or screenshots exist.

## Backend development once prerequisites are available

Requires Python 3.12, uv and an isolated PostgreSQL database with pgvector installed.
The full `docker compose up --build` workflow does **not yet exist**.

```sh
cd backend
uv sync
# Set DATABASE_URL to a dedicated development database.
# Set JWT_SECRET to a locally generated random secret, at least 32 bytes.
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Swagger is available at `http://localhost:8000/docs` after successful startup.
In a second shell with the same configuration:

```sh
cd backend
uv run python -m app.workers.auctions
```

Use a separate disposable database for integration tests:

```sh
cd backend
DATABASE_URL="$BIDORA_TEST_DATABASE_URL" uv run alembic upgrade head
DATABASE_URL="$BIDORA_TEST_DATABASE_URL" uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Integration tests insert uniquely named fixtures; destroy the disposable test
 database afterward. They must never run against a shared or production database.

## Coverage and remaining implementation

| Requirement | Status |
|---|---|
| Modular backend structure | Partial |
| Normalized schema and migration | Partial; not executed; cart, embeddings and proxy tables absent |
| Cookie authentication and authorization | Implemented backend; runtime unverified |
| Manual bidding, anti-sniping, idempotency | Implemented; rule tests pass; database behavior unverified |
| Closure and winner allocation | Implemented; unverified |
| SSE snapshots and masked history | Implemented; unverified |
| Catalogue query API, admin product management | Missing |
| Cart, Buy Now, checkout and payment | Missing |
| AI providers, semantic search, recommendations | Missing |
| Seed data, images, demo accounts | Missing |
| React frontend and Playwright | Missing |
| Docker Compose, CI, dependency lockfiles | Missing |
| Full concurrency suite | Missing beyond one unexecuted test |
| Submission documentation and demo | Incomplete |
| Optional proxy bidding | Not implemented |

There are no demo credentials yet. No application has been deployed or pushed.

## Architectural notes

See [concurrency](docs/concurrency.md) and the [implementation plan](docs/implementation-plan.md).
The migration currently imports live model metadata: before submission, replace it
with a frozen explicit Alembic schema so future model edits cannot change historical
migration behavior. Further review must standardize all error responses, add structured
logging, validate production configuration and exercise authentication failure cases.
