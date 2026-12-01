# AegisTrade - Secure Paper Trading System
Security-first paper trading platform for NEPSE, international stocks and crypto, with an admin-only SIEM-like dashboard (ELK/Kibana) and automated active defense: IP blocking, account lockout and session termination. Built with FastAPI, React, PostgreSQL and Redis; verified against OWASP ASVS 5.0 Level 2.

**Status:** Phase 1 (Foundation) in progress

## Planned stack
| Layer | Technology |
|---|---|
| Frontend | React + Tailwind CSS |
| Backend | Python FastAPI |
| Data | PostgreSQL, Redis |
| Edge | Nginx (TLS) |
| Monitoring | ELK Stack + Kibana |
| CI/CD | GitHub Actions |

## Repository layout (target)
```
backend/    FastAPI application
frontend/   React application
infra/      Nginx, ELK, backup scripts
docs/       Threat model, requirements, ASVS checklist, reports
.github/    CI workflows
```

## Security targets
- OWASP ASVS 5.0 Level 2
- OWASP Top 10:2025 coverage
- Zero Critical/High findings at submission

## Getting started
Setup instructions are added as each component lands.
