# Changelog

## [0.1.0] - Week 3: foundation complete
### Added
- Backend: FastAPI service with registration, login, refresh and logout
- Argon2id password hashing (64 MB, t=3, p=4) and AES-256-GCM encryption of name and email
- JWT access tokens (15 min, pinned HS256, issuer/audience checked) tied to a login session
- Single-use rotating refresh tokens with reuse detection that revokes the whole login
- Account lockout, generic error messages, timing equalisation (no user enumeration)
- `get_current_user` and `require_role` dependencies (role re-read from the database)
- Tamper-evident audit log: SHA-256 hash chain, HMAC signature, truncation detection,
  `python -m app.verify_audit` command
- Alembic migrations with append-only triggers on audit tables (PostgreSQL)
- Test suite that runs on SQLite (fast) or PostgreSQL (full, used in CI)
- Frontend: Vite + React + Tailwind shell using the AegisTrade design tokens
- Sign-in and registration pages, protected routes, in-memory token handling with silent refresh
- CI: gitleaks, ruff, backend tests on PostgreSQL, frontend lint/test/build

### Security notes
- React Router 7 is used because the 6.x line has known high-severity advisories
- `npm audit` reports 0 vulnerabilities at release time

## [0.0.1] - Weeks 1-2
- Repository scaffold, Docker Compose, threat model, requirements, pre-commit and CI
- Backend skeleton, database models, crypto helpers, register and login endpoints
