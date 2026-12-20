# AI integration

Language generation and embedding generation have separate structural Python
Protocols and independent provider configuration. Ollama uses `/api/generate` with
a JSON Schema and `/api/embed`. The hosted implementation uses OpenAI-compatible
chat completion JSON schemas and embedding endpoints. Configure AI_PROVIDER and
EMBEDDING_PROVIDER independently as `ollama` or `hosted`; configure hosted model
names, URL and key using the example environment file. Hosted model support for
JSON Schema and embedding dimensions must be verified for that service.

Search asks the language model for a semantic query, known category, price range,
listing type and sort. Pydantic rejects unknown fields, invalid enums and negative
or inverted ranges. An unknown generated category is discarded. Query builders
apply deterministic database filters; no generated SQL is accepted. Embeddings rank
matching rows by cosine distance. Without vectors, token keyword matching applies.
If model extraction times out or returns invalid JSON, normal keyword search
continues and the UI explains the fallback. Explicit UI filters override AI fields.

The embedding worker includes title, description, category, specifications and tags
in canonical JSON, hashes that source, and skips unchanged vectors. Provider/model
identity and dimensions accompany each stored vector; retrieval selects only the
current identity. Vectors with invalid dimensions, non-finite values or zero norm
are rejected. A product lock and source recheck prevent publishing embeddings for
an obsolete edit. Admin changes delete the old embedding; the periodic worker
rebuilds it. A model change therefore cannot silently mix incompatible vectors.
When switching a hosted service deployment without changing its model name, change
the configured base URL or model identifier to force re-embedding.

Similar products use stored product vectors, exclude the source and unavailable
listings, and return only database products. Without a matching vector, the fallback
uses available products from the same category. This is intentionally conservative.

HTTPX imposes inference timeouts and one controlled retry for connection/read
failures. Search also has an overall timeout budget. Inference latency is logged;
keys, prompts and passwords are not logged by the provider. `/api/ai/status` exposes
local model availability and matching embedding count without keys. Backfill retries
later on failure instead of blocking startup.

The initializer downloads missing models only. qwen2.5:3b is about 1.9GB and
nomic-embed-text about 274MB; initial container and dependency downloads are additional.
CPU inference is supported. Allow roughly 8GB RAM minimum; 12GB or more is more
comfortable with browsers and Docker builds. Latency depends heavily on CPU and cold
model loading. A 10-second search budget may fall back on slower machines; increase
AI_TIMEOUT_SECONDS for demonstrations after measuring. `/api/ai/status` is readiness,
not a guarantee that inference will meet that budget.

After initial downloads, normal Compose startup can reuse images, volumes, fonts,
photos, models and dependencies without internet. Do not use --build offline unless
all builder inputs/base images are cached. A hosted provider inherently needs network.
No hosted credentials were supplied, so hosted compatibility and comparative hosted
benchmarks remain unverified.

Run the reproducible benchmark with:

```sh
docker compose exec backend uv run python -m app.ai.benchmark --runs 3
```

It emits raw measured durations, schema-valid response counts and error types for
three fixed prompts. Hosted runs appear only when HOSTED_API_KEY is configured.
It measures schema validity and latency, not semantic correctness; review filter
values separately. No fabricated benchmark values are included.
