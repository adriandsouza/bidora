from secrets import compare_digest

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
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

app = FastAPI(title="Bidora", version="1.0.0")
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
        if request.cookies.get("session") and not compare_digest(
            request.cookies.get("csrf", ""), request.headers.get("x-csrf-token", "!")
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


app.include_router(auth_router)
app.include_router(auction_router)


app.include_router(cart_router)
app.include_router(orders_router)


app.include_router(catalogue_router)

app.include_router(admin_router)

app.include_router(ai_router)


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
