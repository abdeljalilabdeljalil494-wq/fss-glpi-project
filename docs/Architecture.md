# Architecture and trust boundaries

## System overview

The operational application is a small Python WSGI service with static French HTML/CSS/JavaScript interfaces. It uses Python's standard library for the application and SQLite for portal-owned state. GLPI REST API v1 is the system of record for tickets and consumable stock; an OpenAI-compatible AI service is optional and is called only from the backend. GitHub Pages in `site/` is a separate, informational website and does not host the operational application.

```text
Browser ── same-origin JSON/HTML ──> app.py (WSGI)
                                      ├── SQLite (accounts, audit, workflows, settings)
                                      ├── GLPI REST API (tickets and stock system of record)
                                      └── configured AI endpoint (optional; prompts/context leave the service)
```

The browser never receives GLPI credentials or the AI API key. API responses and AI context must still be treated as sensitive data; use HTTPS and an institution-approved AI provider before real records are processed.

## Main components

- `app.py`: request routing, JSON input limits, authentication/session validation, role and stock-scope checks, GLPI/AI clients, ticket and stock workflows, audit events, health endpoints, and static file serving.
- `static/`: administrator/general portal, separate magasinier portal, login pages, and frontend behavior.
- `wsgi.py`: Gunicorn entry point; initializes SQLite and starts the single-process background loop for scheduled backups/agent rounds.
- SQLite: local user credentials and links, session revocations, settings, stock entity mappings, movement history, ticket events, agent messages, transfer workflow and audit records. Item quantities and ticket records remain in GLPI.
- GLPI adapter: server-side REST client with bounded timeouts/responses, reusable session token, short-lived read cache, and serialized writes within one process.
- AI adapter: optional server-side chat-completions client and constrained tools. Sensitive actions remain behind role checks and explicit application workflows; the provider can receive the prompt and authorized context.

## Authentication and authorization

- Local accounts use salted PBKDF2-HMAC-SHA256 password hashes. Sessions are signed, expiring, HttpOnly cookies; production cookies are Secure when `APP_ENV=production`. Logout revokes the current session identifier and password changes invalidate prior sessions.
- Application roles are `admin`, `technician`, and `user`. The dedicated magasinier experience is a `user` account assigned one `stock_entity_code`; it is not a separate elevated role. Stock access is checked by the backend against that assignment. The administrator has the global stock scope. Do not infer institutional approval of this role model: map it to an approved GLPI profile/entity matrix before rollout.
- Mutating API requests require JSON and perform Origin/Sec-Fetch-Site checks. SameSite cookies and security headers provide additional browser defenses. These controls should be reviewed against the actual reverse-proxy topology.
- Authentication throttling, the GLPI session/read cache, and stock-write lock are process-local. They are not distributed controls.

## Data flow and persistence

1. Login verifies the password hash and issues the relevant portal cookie.
2. Authenticated routes load current account/role/scope from SQLite and enforce backend authorization.
3. Ticket/stock operations call GLPI; portal-specific movement/event records are written to SQLite. Stock write workflows preserve manual-review states when a remote transfer may have partially succeeded.
4. Assistant requests may include user messages and role-authorized ticket/stock context. Conversation history is not persistently stored by the application, but the configured provider's handling/retention is external and requires institutional approval.
5. `/api/health` is a liveness/SQLite check. `/api/ready` also requires GLPI configuration; it does not prove that GLPI is reachable.
6. The single application process runs the background loop for scheduled backups and optional scheduled agent rounds. This loop is started both by the local server entry point and by `wsgi.py` under Gunicorn.

## Deployment constraint: one process

`GLPI_SESSION`, read cache, rate limiter, and stock-write locks are in-memory process-local state. The production Docker image therefore runs **one Gunicorn gthread worker process with bounded threads**. Do not increase `--workers`, deploy multiple replicas, or run parallel copies against the same application database until shared coordination/cache and distributed rate limiting have been implemented and concurrency-tested. A single process is a deliberate consistency constraint, not horizontal scalability.

## Security posture and known limits

Implemented defenses include parameterized SQLite queries, password hashing, role/scope checks in API routes, body size limits, request timeouts, output escaping in the frontend, CSV formula neutralization, response security headers, integration response bounds, and sanitized upstream errors. These are useful controls, not a production certification.

Before institutional production use, complete a deployment-specific threat review; enforce HTTPS and trusted-proxy configuration; decide on SSO/MFA and account lifecycle; approve AI data handling or disable AI; test against the actual GLPI release and configuration; set log/audit retention and backup/restore procedures; and exercise authorization with representative accounts. There is no verified live GLPI contract test or production load test in this repository's automated suite.