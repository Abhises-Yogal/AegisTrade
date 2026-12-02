# Threat Model (STRIDE) - v0.1

Method: STRIDE per element on a data-flow diagram.
Status: initial version, reviewed again at end of Phase 3 (week 9) and Phase 4 (week 12).

## 1. System overview

```mermaid
flowchart LR
    U[User browser] -->|HTTPS| N[Nginx TLS]
    A[Admin browser] -->|HTTPS| N
    N --> API[FastAPI backend]
    API --> DB[(PostgreSQL)]
    API --> R[(Redis)]
    API -->|HTTPS| EXT[Market APIs: Alpha Vantage, CoinGecko, NEPSE sources]
    API -->|JSON logs| ELK[ELK Stack]
    ELK --> K[Kibana admin dashboard]
    ELK -->|findings| DEF[Active defense engine]
    DEF --> R
    DEF --> DB
```

## 2. Assets

| ID | Asset | Why it matters |
|---|---|---|
| A1 | User credentials and MFA secrets | Account takeover |
| A2 | PII (name, email, phone) | Privacy, legal exposure |
| A3 | Wallet balances, holdings, transactions | Integrity of the ledger |
| A4 | Session and refresh tokens | Impersonation |
| A5 | Audit log | Forensic trust, non-repudiation |
| A6 | Admin functions and SIEM data | Full platform control, attacker visibility |
| A7 | Secrets and keys (JWT, PII key, HMAC key) | Break all crypto controls |

## 3. Trust boundaries

| ID | Boundary |
|---|---|
| TB1 | Internet to Nginx |
| TB2 | Nginx to backend |
| TB3 | Backend to PostgreSQL / Redis |
| TB4 | Backend to external market APIs |
| TB5 | Normal user plane to admin plane |
| TB6 | Source repository to CI/CD |

## 4. Threats and mitigations

Likelihood (L) and Impact (I): Low / Medium / High / Critical.

| ID | Element | Threat | STRIDE | L | I | Planned mitigation | Week |
|---|---|---|---|---|---|---|---|
| T01 | Login | Credential stuffing / brute force | S | High | High | Argon2id, lockout, rate limiting, progressive IP blocking, SIEM rule | 2, 7, 15 |
| T02 | Login | Account enumeration via responses or timing | I | High | Medium | Generic errors, dummy hash verify, uniform register response | 2 |
| T03 | Tokens | Refresh token theft and replay | S | Medium | High | Rotation, reuse detection, family revocation, short access TTL | 3, 7 |
| T04 | Tokens | JWT forgery / algorithm confusion | S, T | Low | Critical | Pinned algorithm, iss/aud checks, strong secret | 3 |
| T05 | Admin plane | Privilege escalation to admin | E | Low | Critical | RBAC, separate JWT audience, step-up MFA, admin audit trail | 6, 8 |
| T06 | API | IDOR on portfolios and orders | I, E | Medium | High | Ownership checks on every query, authorization regression tests | 5, 11 |
| T07 | API | SQL injection | T, I | Low | Critical | Parameterised queries via ORM, validation, SAST | 2, 10 |
| T08 | Trading engine | Race condition (double spend, negative balance) | T | Medium | High | SERIALIZABLE isolation, row locks, concurrency tests | 5 |
| T09 | Trading engine | Tampering with executed trades | T, R | Low | High | Append-only transactions table, INSERT-only DB role | 5, 9 |
| T10 | Audit log | Log tampering or deletion | T, R | Low | High | SHA-256 hash chain, HMAC, integrity job, no UPDATE/DELETE grants | 3, 9 |
| T11 | Database | PII exposure after DB leak | I | Low | High | AES-256-GCM field encryption, keyed email hash, encrypted backups | 2, 9 |
| T12 | Market data | Poisoned or stale prices from external sources | T | Medium | Medium | Validation, staleness check, adapter fallback, cache TTL | 4 |
| T13 | API | Denial of service / resource exhaustion | D | Medium | Medium | Rate limiting, request size limits, container limits, Locust tests | 7, 15 |
| T14 | Frontend | XSS leading to token theft | I, E | Medium | High | CSP, httpOnly cookies, output encoding, no inline scripts | 7, 8 |
| T15 | CI/CD | Secret leakage or malicious dependency | I, T | Medium | High | gitleaks, pre-commit, pip-audit, npm audit, pinned versions | 1, 10 |
| T16 | SIEM | Log injection / forged events | T, S | Medium | Medium | Structured JSON logging, never log raw user input unescaped | 13 |
| T17 | Active defense | Attacker abuses defenses to lock out victims | D | Medium | Medium | Progressive thresholds, expiring blocks, admin override, allowlist | 15 |
| T18 | Secrets | Key or secret committed or leaked | I | Medium | Critical | .env ignored, gitleaks, env-based config, rotation procedure | 1, 9 |

## 5. Assumptions and out of scope
- Single-host proof-of-concept deployment; no cloud-provider threats.
- No real money or real brokerage integration.
- Physical access and supply-chain attacks on upstream OS images are out of scope.
- External market API providers are untrusted for data integrity, trusted for availability only on a best-effort basis.

## 6. Review log
| Date | Version | Change |
|---|---|---|
| (add date) | 0.1 | Initial STRIDE pass |
