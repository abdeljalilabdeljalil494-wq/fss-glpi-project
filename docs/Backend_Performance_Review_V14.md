# Backend Performance, Security & Reliability Review — V14

Date: 2026-12-05  
Baseline: V13 backend-performance package  
Scope: WSGI request lifecycle, SQLite account and transfer metadata, GLPI REST writes, authentication/session invalidation, stock transfer recovery, operational diagnostics, and the admin/magasinier transfer-review UI.

## Executive summary

V14 is a hardening release rather than a claim of a new end-to-end speed record. It keeps the V13 request-path optimizations and concentrates on failure modes that could affect account security or physical stock accuracy. The principal change is a persisted transfer saga: every irreversible step is recorded before and after the external GLPI operation. When the result of a debit/credit is uncertain, the workflow is marked for human reconciliation instead of inviting an unsafe blind retry.

## Changes implemented

### Authentication and account protection

- Added `users.session_version` and signed this version into both admin and dedicated magasinier session cookies.
- Password changes and admin password resets increment the version, invalidating all previously issued sessions for that account. The self-service page reloads after a successful password change so the user is required to authenticate again.
- Password hashes are checked for their expected decoded structure before PBKDF2 verification. Unknown usernames use a fixed dummy PBKDF2 hash to reduce the obvious username-existence timing difference.
- Newly set passwords are restricted to 12–200 characters across setup, account creation, admin reset, and self-service change; login input is capped at 200 characters for compatibility with existing accounts.
- Last-administrator demotion and deletion are protected by a SQLite `BEGIN IMMEDIATE` transaction so concurrent admin changes cannot race through a check-then-write window.
- Added browser security headers: `Permissions-Policy`, `Cross-Origin-Opener-Policy`, and `X-Permitted-Cross-Domain-Policies`, alongside the existing CSP, frame, MIME, referrer and production HSTS headers.

### Stock transfer saga and recovery

A transfer between GLPI entities cannot be one atomic transaction because the debit and credit are separate remote REST writes. V14 persists the following execution phases:

`preparing` → `debit_started` → `source_debited` → `credit_started` → `destination_credited` → `completed`

- The destination item is prepared before the source quantity is debited.
- A fresh GLPI snapshot and source-quantity check run immediately before the debit.
- The phase is saved before the source debit and between remote writes.
- An error before a possible debit becomes `failed`; an error after the first potentially irreversible write becomes `needs_review`.
- At startup, any transfer left in `running` is conservatively moved to `needs_review`, because the process may have stopped after GLPI committed a remote write but before SQLite recorded the result.
- The admin-only `/api/transfers/reconcile` action records an operator note and the operator/time after they compare both stocks in GLPI. It only records that verification; it does not change quantities in GLPI.
- The admin and magasinier dashboards show the manual-review state and separate review KPIs from ordinary pending transfers. Storekeepers receive the operational status but not internal error diagnostics or admin reconciliation notes.
- All non-GET GLPI REST writes are serialized by a re-entrant process-local lock; complete transfer execution retains the lock across the remote saga.

### Validation and operational diagnostics

- Rejected Python booleans in numeric stock/transfer fields; Python treats `bool` as a subclass of `int`, so a plain `isinstance(value, int)` check was not sufficient.
- Added request IDs and `Server-Timing: app;dur=...` to responses. Slow requests (1.5 seconds or more) and server failures are logged with request ID, method, path, status and measured application time.
- Added a readiness distinction: `/api/health` is a liveness/SQLite check; `/api/ready` additionally requires GLPI URL and credentials to be configured. Readiness does not perform a live GLPI network probe.
- Bound GLPI and AI response sizes using `GLPI_MAX_RESPONSE_BYTES` (default 16 MiB) and `AI_MAX_RESPONSE_BYTES` (default 2 MiB).
- `http_status()` now maps `409 Conflict`, `413 Payload Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Entity`, and `504 Gateway Timeout` explicitly.
- Preserved the V13 database-init optimization, WAL/indexes, GLPI session reuse, short read cache, stock aggregation, bounded WSGI threads, rate-limit cleanup, and configurable network timeouts.

## Configuration added in V14

| Variable | Default | Purpose |
|---|---:|---|
| `GLPI_MAX_RESPONSE_BYTES` | `16777216` | Maximum response body read from GLPI |
| `AI_MAX_RESPONSE_BYTES` | `2097152` | Maximum response body read from the AI provider |

Existing V13 variables remain active: `GLPI_SESSION_TTL`, `GLPI_READ_CACHE_TTL`, `GLPI_HTTP_TIMEOUT`, `AI_HTTP_TIMEOUT`, `AI_HELPER_TIMEOUT`, `MAX_REQUEST_WORKERS`, and `LOGIN_IP_LIMIT`.

## Validation performed

- `python -m py_compile app.py`: passed.
- `python -m pytest -q tests`: **67 passed**.
- `python -m unittest discover -s tests -q`: **67 passed**.
- `node --check` for every shipped frontend JavaScript file: passed.
- `python -m compileall -q app.py tests`: passed.
- Branch-aware Coverage.py run: `app.py` 71% statement/branch aggregate coverage; this is not a target or proof of complete behavior coverage.
- ZIP integrity and archive-content checks: recorded after packaging in the release handoff.

New regression tests cover last-admin protection, admin and magasinier session invalidation, self-service password session invalidation, transfer partial failure and manual reconciliation, interrupted transfer recovery, pre-debit failure classification, boolean numeric rejection, request diagnostics/security headers, readiness semantics, and visibility of review-required transfers in the stock overview.

## Limits and production cautions

1. No real GLPI server, GLPI API credentials, or AI-provider credentials were available in this environment. The integration tests use a fake GLPI implementation. End-to-end behavior, GLPI version compatibility, remote latency, TLS, provider availability and actual production load remain unverified.
2. The stock lock, GLPI session cache, GLPI read cache and rate limiter are process-local. The included bounded server uses one Python process. Do not scale to multiple WSGI processes or hosts before introducing shared coordination (for example, a distributed lock and shared cache) and testing simultaneous stock writes.
3. A `needs_review` state is intentionally conservative. An administrator must compare source and destination quantities in GLPI before recording reconciliation. The reconciliation endpoint does not itself repair or adjust stock quantities.
4. `/api/ready` confirms mandatory GLPI configuration values exist; it is not a successful live connectivity test. Use `/api/glpi/health` from an authenticated admin session or `check_glpi.py` for a controlled upstream check.
5. The built-in `wsgiref` server is for local/pilot use behind a trusted HTTPS reverse proxy, not direct public exposure. Production service supervision, firewalling, HTTPS, log rotation, backup/restore drills and authorized load tests remain deployment responsibilities.
6. The short GLPI read cache means a direct external change in GLPI can take up to `GLPI_READ_CACHE_TTL` seconds to show in read-only portal views. Mutation preconditions bypass the cache and portal writes invalidate it.
7. Ruff/Bandit and a real browser automation stack were not present in the environment; validation used Python compilation, unit/regression tests, JavaScript syntax checking, focused source review and package integrity checks.

## Release and data preservation

The V14 archive intentionally excludes `.env`, `data/app.sqlite3`, SQLite WAL/SHM files, caches, and test coverage artifacts. The SQLite migration is additive and runs at startup. Back up `.env`, `data/app.sqlite3`, and `data/backups/` before deployment; extract the release source over the project while preserving those local files, then verify `/api/health`, `/api/ready`, GLPI connectivity, both portal logins, stock reads, and a controlled transfer in a staging GLPI environment.
