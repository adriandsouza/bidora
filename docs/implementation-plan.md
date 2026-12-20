# Implementation milestones

1. Establish pinned tooling, Compose, relational model and Alembic migrations.
2. Implement cookie authentication, CSRF, buyer isolation and admin authorization.
3. Build catalogue and transactional bidding, checkout and closure services.
4. Add committed-state SSE, AI providers, embeddings, search and recommendations.
5. Build a responsive React storefront and admin tools with local assets.
6. Add PostgreSQL concurrency and Playwright scenarios; run available verification.
7. Document operation, decisions, interview explanations and observed limitations.

Mandatory features precede optional proxy bidding. No in-process mutex may determine
auction correctness. Never report an unexecuted check as passing.

## Final milestone status

All seven implementation milestones have working deliverables. Local backend and
browser checks pass; detailed evidence and unverified boundaries are recorded in
verification.md. Optional proxy bidding and listing assistance were deliberately
excluded. See README for known limitations rather than interpreting this as
production readiness or a claim of complete verification on every platform.
