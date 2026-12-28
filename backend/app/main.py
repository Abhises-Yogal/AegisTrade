import logging

from fastapi import FastAPI, Request, Response

from .routers import auth

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

# The database schema is created and changed by Alembic: run `alembic upgrade head`.
app = FastAPI(title="Secure Paper Trading API")


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    """Baseline headers. The full set (CSP, HSTS) is added in Week 8."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(auth.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
