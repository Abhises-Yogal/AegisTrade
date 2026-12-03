# Requirements and Scope - v0.1

## 1. Scope

**In scope**
- Paper trading with market orders only
- 5 to 10 assets per market (NEPSE, one international stock source, crypto)
- User accounts with MFA, admin role
- Admin-only SIEM-like dashboard (ELK + Kibana) and active defense engine
- Tamper-evident audit log
- DevSecOps pipeline and full security testing

**Out of scope**
- Limit, stop and margin orders
- Real money, real brokerage connectivity
- Mobile apps
- Multi-region or high-availability deployment

## 2. Roles
| Role | Description |
|---|---|
| Visitor | Unauthenticated; can register and log in |
| User | Trades with virtual funds, views own portfolio |
| Admin | Views security dashboard, manages users, acknowledges alerts |

## 3. Functional requirements

| ID | Requirement | Priority | Week |
|---|---|---|---|
| FR-01 | A visitor can register with email and password | Must | 2 |
| FR-02 | A user can log in, log out and refresh a session | Must | 2-3 |
| FR-03 | A user can enable TOTP MFA and use recovery codes | Must | 6 |
| FR-04 | A user can view market quotes for supported assets | Must | 4 |
| FR-05 | A user can place buy and sell market orders | Must | 5 |
| FR-06 | A user can view portfolio value, holdings and P/L | Must | 5 |
| FR-07 | A user can view transaction history | Must | 5 |
| FR-08 | A user can view and revoke their active sessions | Should | 7 |
| FR-09 | An admin can view security events and alerts | Must | 14 |
| FR-10 | An admin can acknowledge and resolve alerts | Must | 14 |
| FR-11 | An admin can disable or unlock a user account (with reason) | Should | 8 |
| FR-12 | The system blocks malicious IPs automatically | Must | 15 |

## 4. Security requirements

Verification target: OWASP ASVS 5.0 Level 2 (map each item to the exact ASVS requirement ID in the week 9 checklist).

| ID | Requirement | ASVS area |
|---|---|---|
| SR-01 | Passwords hashed with Argon2id; minimum length 12 | Authentication |
| SR-02 | Generic authentication errors; no user enumeration | Authentication |
| SR-03 | Account lockout after repeated failures | Authentication |
| SR-04 | Short-lived access tokens; rotating refresh tokens with reuse detection | Session Management, Self-contained Tokens |
| SR-05 | Server-side enforcement of RBAC and object ownership on every request | Authorization |
| SR-06 | Step-up authentication for administrative actions | Authentication, Authorization |
| SR-07 | All database access uses parameterised queries | Encoding and Sanitization |
| SR-08 | All input validated server-side against a strict schema | Validation and Business Logic |
| SR-09 | PII encrypted at rest with AES-256-GCM; keys held outside the repo | Cryptography, Data Protection |
| SR-10 | TLS for all traffic; HSTS and security headers set | Secure Communication, Configuration |
| SR-11 | Security-relevant events logged; audit log is append-only and hash-chained | Security Logging and Error Handling |
| SR-12 | Errors never leak stack traces or internals | Security Logging and Error Handling |
| SR-13 | Rate limiting on authentication and trading endpoints | API and Web Service |
| SR-14 | Trades are atomic and race-free | Validation and Business Logic |
| SR-15 | No secrets in source control; dependencies audited on every commit | Configuration, Secure Coding |

## 5. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-01 | Runs on a 16 GB RAM machine via Docker Compose |
| NFR-02 | Minimum 60% unit test coverage |
| NFR-03 | API responses under 500 ms for non-market endpoints at demo load |
| NFR-04 | Only free and open-source tooling |

## 6. User stories (sample)
- As a student, I can register and enable MFA so my account is protected.
- As a user, I can buy 10 shares of an asset and see my cash and holdings update correctly.
- As an admin, I can see repeated failed logins from one IP and watch it get blocked.
- As an admin, I can verify that the audit log has not been tampered with.

## 7. Acceptance
- Every Must requirement has at least one automated test.
- Every SR item is mapped to evidence (test, config or pentest result) in the final report.
