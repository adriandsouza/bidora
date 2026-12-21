from pathlib import Path
from secrets import compare_digest

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.ai.router import router as ai_router
from app.auctions.router import router as auction_router
from app.auth.router import router as auth_router
from app.cart.router import router as cart_router
from app.catalogue.admin import router as admin_router
from app.catalogue.router import router as catalogue_router
from app.core.config import settings
from app.core.exceptions import Conflict
from app.core.logging import configure_logging
from app.orders.router import router as orders_router

configure_logging()

app = FastAPI(title="Bidora", version="1.0.0", docs_url=None, redoc_url=None)
app.mount(
    "/api/docs-assets",
    StaticFiles(directory=Path(__file__).parent / "static" / "swagger"),
    name="docs-assets",
)


@app.get("/docs", include_in_schema=False)
async def api_docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Bidora API",
        swagger_js_url="/api/docs-assets/swagger-ui-bundle.js",
        swagger_css_url="/api/docs-assets/swagger-ui.css",
        swagger_favicon_url="data:,",
        swagger_ui_parameters={"validatorUrl": None},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key"],
)


@app.middleware("http")
async def csrf_guard(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin not in settings.allowed_origins:
            return JSONResponse({"error": {"message": "Untrusted request origin"}}, status_code=403)
        csrf_cookie = request.cookies.get("csrf", "")
        csrf_header = request.headers.get("x-csrf-token", "")
        if request.cookies.get("session") and (
            not csrf_cookie or not csrf_header or not compare_digest(csrf_cookie, csrf_header)
        ):
            return JSONResponse({"error": {"message": "CSRF validation failed"}}, status_code=403)
    return await call_next(request)


@app.exception_handler(Conflict)
async def conflict_handler(request: Request, error: Conflict):
    return JSONResponse(
        {"error": {"message": error.message, "state": error.state}}, status_code=409
    )


@app.get("/api/health")
async def health():
    return {"status": "ok"}


for router in (
    auth_router,
    auction_router,
    cart_router,
    orders_router,
    catalogue_router,
    admin_router,
    ai_router,
):
    app.include_router(router)


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    return JSONResponse(
        {"error": {"message": str(error.detail)}},
        status_code=error.status_code,
        headers=error.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    return JSONResponse(
        {
            "error": {
                "message": "Please check the submitted fields",
                "fields": [
                    {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
                    for e in error.errors()
                ],
            }
        },
        status_code=422,
    )
