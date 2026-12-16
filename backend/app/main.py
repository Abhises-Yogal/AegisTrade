from fastapi import FastAPI, Request, Response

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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
