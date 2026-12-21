# Development

## Configuration

Compose works without an `.env` file. Copy `.env.example` to `.env` to override values.
Do not commit `.env` or hosted API keys. For production, supply a strong JWT_SECRET,
replace the local PostgreSQL password, set COOKIE_SECURE=true behind HTTPS, restrict
ALLOWED_ORIGINS to your actual browser origin and set SEED_DEMO=false. The application
is a take-home demonstration, not a production payment processor.

Generation and embeddings are independently configurable with AI_PROVIDER and
EMBEDDING_PROVIDER (`ollama` or `hosted`). Hosted configuration uses HOSTED_BASE_URL,
HOSTED_API_KEY, HOSTED_LLM_MODEL and HOSTED_EMBEDDING_MODEL; see `.env.example`.
The hosted service must support schema-constrained JSON and the configured embedding
dimensions. `/api/ai/status` reports local model readiness and matching embedding
coverage. No hosted provider key is required for local operation.

## Appearance

Use the moon/sun button in the header to switch between light and dark themes.
The first visit follows the system appearance; explicit choices are saved locally
and applied before the page paints on subsequent visits. The palette uses shared
CSS variables across the storefront, forms, tables and auction/payment states.

The design takes inspiration from Apple's restrained product presentation while
retaining Bidora branding: centered typography, neutral surfaces, blue actions,
compact translucent navigation and rounded photography. The homepage highlights
available Buy Now products; the full catalogue and live-auction views retain all
listing types. Fonts and images remain locally bundled.

Dates use `dd-mm-yyyy, HH:mm IST` with a 24-hour clock, for example
`21-12-2026, 18:30 IST`. Admin auction times use `dd-mm-yyyy HH:mm` and always
represent Indian Standard Time, regardless of the device timezone. The API and
database continue to store timezone-aware UTC timestamps.

## Demo workflow

[Watch or download the demo recording](../artifacts/bidora-demo.mp4)
(5 minutes 40 seconds, 1080p, English captions, no narration). It shows real local AI,
two independent buyers, anti-sniping, checkout, timed closure and winner payment.

The initial seed is idempotent. Three unbid furniture auctions initially end in
3, 6 and 9 minutes. Model downloads do not delay marketplace startup, so reset the
unbid demo timers immediately before recording:

```sh
docker compose exec backend uv run python -m app.seed --reset-demo
```

The reset only touches tagged unbid, unsold auctions and preserves unrelated data.
It will not erase real accepted bids to recreate a timer. For a previously bid demo,
create another short auction in the admin page.

## Optional Docker debugging

Normal startup remains `docker compose up --build`; reviewers do not need Python,
uv, debugger extensions or a debug configuration. The explicitly named
`docker-compose.debug.yml` is not loaded automatically. Its separate image adds
the pinned `debugpy` dependency without adding it to the normal runtime image.

Start the full application with optional backend debugging enabled:

```sh
docker compose -f docker-compose.yml -f docker-compose.debug.yml up -d --build
```

Open the repository root in VS Code. Install Microsoft's **Python** and **Python
Debugger** extensions. In Run and Debug, select **Bidora: attach to Docker backend**
and press **F5**. The checked-in [.vscode/launch.json](../.vscode/launch.json) maps local
`backend/` files to `/app` inside the container. The debugger port is published only
on `127.0.0.1:5678`; the website stays at **http://localhost:8080**. The backend starts
without waiting for attachment, using the usual migrations, seeding and persistent
signing key. Existing database/model volumes and the other services are reused.
Start the full stack with this command even after stopping a previous session;
adding `backend` at the end starts only that service and PostgreSQL, not the website.

To try a breakpoint:

1. Open [catalogue/admin.py](../backend/app/catalogue/admin.py) and click the gutter
   beside the first executable line inside `list_products()`.
2. Attach the debugger, sign in as admin and open **Catalogue management**.
3. Inspect variables or hover over them when the request pauses. Use **F10** to
   step over, **F11** to step into and **F5** to continue. The browser request waits
   while paused. A breakpoint in a worker needs a separate worker debugger; this
   configuration attaches only to the HTTP backend.

Application source is bind-mounted from `backend/app` for debugging. Automatic reload
is intentionally disabled to keep a single process and stable breakpoint attachment.
After editing Python, stop the debugger, restart the backend and attach again:

```sh
docker compose -f docker-compose.yml -f docker-compose.debug.yml restart backend
```

Workers keep running and auction deadlines keep advancing while the backend is
paused; start with catalogue queries. A long pause can also make the backend health
check fail until execution resumes. The first debug image build downloads debugpy;
subsequent starts can reuse the built image offline.

To return to the ordinary runtime, stop the debugger and run:

```sh
docker compose up -d --build
```

This removes the backend's debug-port mapping and source mount without deleting data.
