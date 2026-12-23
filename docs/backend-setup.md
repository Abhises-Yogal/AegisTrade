# Backend setup (Windows PowerShell)

Requires Python 3.12 and Docker Desktop.

```powershell
# 1. databases (from the repo root; root .env must contain the two passwords)
docker compose up -d
docker compose ps                      # postgres and redis should be "healthy"

# 2. python environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt

# 3. backend configuration
cd backend
copy .env.example .env
python scripts\gen_secrets.py          # paste the 3 printed lines into backend\.env
# also put your real POSTGRES_PASSWORD into DATABASE_URL inside backend\.env

# 4. run the API  ->  http://127.0.0.1:8000/docs
uvicorn app.main:app --reload

# 5. run tests
pytest --cov=app
```

## Endpoints (Week 2)
| Method | Path | Notes |
|---|---|---|
| GET | /health | liveness check |
| POST | /auth/register | same response whether or not the email exists |
| POST | /auth/login | generic 401 for every failure; lockout after 5 failures |

Login returns a placeholder body until JWT tokens are added in Week 3.
