from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response

from .db import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Development convenience only. Replaced by Alembic migrations in Week 3.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Secure Paper Trading API", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    """Baseline headers. The full set (CSP, HSTS) is added in Week 8."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
