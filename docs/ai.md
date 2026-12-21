# AI features

Generation and embeddings use separate Python Protocols. Product embeddings include
canonical title, description, category, specifications and tags. Source fingerprints
skip unchanged products; a locked source recheck prevents stale writes after edits.
Retrieval selects only matching provider/model identities and dimensions, so models
are never mixed. Missing vectors fall back to category recommendations. HTTPX uses
bounded retries and timeouts; the whole search has a configurable 10-second budget.
Cold model loading can exceed that budget, so warm inference before recording or
adjust AI_TIMEOUT_SECONDS after measuring. Keep hosted model identifiers distinct
when changing deployments so embeddings are regenerated.

The optional reproducible benchmark measures inference latency and schema validity:

```sh
docker compose exec backend uv run python -m app.ai.benchmark --runs 3
```

Hosted comparison runs only when HOSTED_API_KEY is configured. These measurements
do not substitute for checking semantic relevance; existing local observations are
in [benchmark-local.json](benchmark-local.json).

## Request flows

### AI-assisted search and degradation

```mermaid
sequenceDiagram
    participant UI as Catalogue search
    participant API as Catalogue router
    participant LLM as Generation provider
    participant E as Embedding provider
    participant DB as PostgreSQL with pgvector
    UI->>API: GET /api/products?q=red leather sofa under 50k&smart=true
    API->>DB: Read allowed category names
    API->>LLM: Request structured SearchIntent JSON with schema
    LLM-->>API: Generated JSON or inference error
    API->>API: Validate with Pydantic, discard unknown category
    API->>E: Embed interpreted semantic query
    E-->>API: Vector or inference error
    alt Valid intent and compatible vector within timeout
        API->>DB: Apply deterministic filters and join matching model embeddings
        API->>DB: Order by cosine distance for default sort, paginate
        opt No matching embedded rows yet
            API->>DB: Retry keyword query with the same deterministic filters
            API->>API: Mark fallback
        end
    else Timeout, unavailable provider, invalid JSON or invalid vector
        API->>API: Restore original keyword query, mark fallback
        API->>DB: Keyword search with explicit URL filters
    end
    DB-->>API: Actual catalogue products only
    API-->>UI: Products, interpreted filters and ai_fallback flag
    UI->>UI: Show editable filter chips and fallback indicator when applicable
```

The LLM never generates SQL. Explicit URL filters take precedence over extracted
filters; explicit non-default sorting is preserved. Generation and embedding providers can
be configured independently. Ordinary keyword search remains available without AI.

Code: [search orchestration](../backend/app/catalogue/router.py),
[validated intent](../backend/app/ai/search/schemas.py), [provider implementations](../backend/app/ai/providers/clients.py),
[search controls](../frontend/src/pages/Discovery.tsx).

### Admin edits, embedding refresh and similar products

```mermaid
sequenceDiagram
    participant Admin as Admin browser
    participant API as Admin and catalogue routers
    participant DB as PostgreSQL with pgvector
    participant W as Embedding worker
    participant E as Embedding provider
    participant Buyer as Product detail browser
    Admin->>API: POST or PUT /api/admin/products with UTC auction times
    API->>API: Validate session, ADMIN role and product input
    API->>DB: BEGIN, lock existing auction, then product if editing
    API->>API: Reject edits after auction bidding or closure
    API->>DB: Save product, image and auction rules, invalidate old embedding
    API->>DB: COMMIT
    API-->>Admin: Saved product ID
    loop Backfill pass followed by a 30-second wait
        W->>DB: Read product content, category and previous fingerprint/model
        opt Embedding missing, stale or from another model
            W->>E: Embed title, description, category, specifications and tags
            E-->>W: Vector
            W->>DB: BEGIN, lock product and recheck source
            alt Source is unchanged
                W->>DB: Upsert vector, model identity and fingerprint, COMMIT
            else Product was edited during inference
                W->>DB: Finish without publishing stale vector
            end
        end
    end
    Buyer->>API: GET /api/products/{id}/similar
    API->>DB: Read source product and embedding
    alt Compatible source embedding exists
        API->>DB: Rank other available products with same-model vectors by cosine distance
    else No compatible source embedding
        API->>DB: Find other available products in the same category
    end
    DB-->>API: Up to four products, excluding the source product
    API-->>Buyer: Similar products
```

Embedding inference runs outside the write transaction. A failed backfill pass logs
the failure and retries after its wait; it does not block product saves or browsing.
If a compatible source embedding exists but no other embedded products qualify,
the current similarity endpoint returns an empty list. Admin wall-clock inputs use
IST and are converted to UTC before submission.

Code: [admin UI](../frontend/src/pages/Administration.tsx), [admin persistence](../backend/app/catalogue/admin.py),
[embedding worker](../backend/app/workers/embeddings.py), [embedding refresh](../backend/app/ai/embeddings/service.py),
[similar products](../backend/app/catalogue/router.py).
