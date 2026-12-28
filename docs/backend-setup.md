# Backend setup (Windows PowerShell)

Requires Python 3.12 (3.11 minimum) and Docker Desktop.

## 1. Databases
```powershell
# repo root; the root .env must contain POSTGRES_PASSWORD and REDIS_PASSWORD
docker compose up -d
docker compose ps                         # postgres and redis should be "healthy"
```

## 2. Python environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt
```

## 3. Configuration (backend\.env)
```powershell
cd backend
copy .env.example .env
python scripts\gen_secrets.py             # prints 4 secret lines: paste them into backend\.env
```
Also put your real `POSTGRES_PASSWORD` into `DATABASE_URL` in `backend\.env`.
`AUDIT_HMAC_KEY` signs the audit log. Back it up: without it the log can no longer be verified.

## 4. Create the schema (Alembic)
```powershell
alembic upgrade head
alembic current                           # prints: 0001 (head)
```
The schema is owned by migrations. Never edit tables by hand and never use `create_all`.

Starting over (this DELETES all dev data, never do it on anything you care about):
```powershell
cd ..; docker compose down -v; docker compose up -d; cd backend
alembic upgrade head
```

## 5. Run
```powershell
uvicorn app.main:app --reload             # http://127.0.0.1:8000/docs
python -m app.verify_audit                # audit chain integrity check (exit code 1 if tampered)
```

## 6. Tests
Two modes, same tests:

| Mode | When | Command |
|---|---|---|
| SQLite (fast) | everyday work | `pytest -q` (PostgreSQL-only tests are skipped) |
| PostgreSQL (full) | before every push, and in CI | see below |

```powershell
# one-time: create a separate TEST database (its name MUST end with _test)
docker compose exec postgres psql -U trader -d postgres -c "CREATE DATABASE papertrading_test"

# every time
$env:TEST_DATABASE_URL = "postgresql+psycopg://trader:YOUR_POSTGRES_PASSWORD@localhost:5432/papertrading_test"
pytest -q
Remove-Item Env:TEST_DATABASE_URL         # back to SQLite mode
```
PostgreSQL mode drops and rebuilds the `public` schema of the test database using the real
migrations. The suite refuses to start unless the database name ends with `_test`, so it can
never wipe your dev database. The database user must be a superuser (the `trader` user from
the Docker image is).

Coverage: `pytest --cov=app --cov-report=term-missing`

## Endpoints
| Method | Path | Notes |
|---|---|---|
| GET | /health | liveness |
| POST | /auth/register | `full_name`, `email`, `password` (min 12). Same response whether or not the email exists |
| POST | /auth/login | returns `access_token` (15 min) and `refresh_token` (7 days, single use) |
| POST | /auth/refresh | rotates the refresh token; replaying an old one revokes the whole login |
| POST | /auth/logout | revokes the login; always 204 |
| GET | /auth/me | needs `Authorization: Bearer <access_token>` |
