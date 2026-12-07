# Backend Performance & Reliability Review — V13

Date: 2026-12-04  
Scope: Python WSGI backend, SQLite access, GLPI REST integration, stock aggregation, rate limiting, request concurrency.

## Executive summary

The V12 backend had three avoidable sources of latency and load: database schema initialization ran on every HTTP request; every GLPI operation opened a new REST session and closed it immediately; and stock/dashboard reads repeatedly paged through GLPI consumable records. V13 removes those repeated costs while retaining GLPI as the stock/ticket source of truth and preserving the existing role checks and seven-stock model.

## Changes implemented

| Area | Before | V13 behavior | Expected effect |
|---|---|---|---|
| SQLite schema | `init_db()` on every request | One-time initialization/migration per DB path, protected by a lock | Removes repeated DDL/schema inspection from the request path |
| SQLite concurrency | Default journal mode | WAL, SQLite connection timeout of 5 seconds, prepared-statement cache | Better reader/writer coexistence and fewer avoidable lock stalls |
| SQL access paths | No dedicated indexes on operational tables | Indexes for stock movement date/store queries, transfer sender/receiver/status, inboxes, ticket history, audit chronology, and user-store lookup | Less table scanning as local history grows |
| GLPI sessions | `initSession` + API call + `killSession` for every operation | Reuses one server-side session token per GLPI credential configuration; refreshes once after HTTP 401 | Removes two network round trips from most single-call operations after the initial session setup |
| GLPI stock reads | Full paged lists fetched repeatedly | Shared in-process snapshot cache, 8-second default TTL, invalidated after successful GLPI writes; mutation preconditions force a fresh GLPI read | Avoids duplicate downloads for reads without allowing cached quantities to authorize a stock debit |
| Multi-store calculations | Re-scanned the full item/consumable arrays for each store | One-pass aggregation across requested stores | Reduces repeated CPU work in seven-store overview/insights/agent reads |
| Stock allocation | Parallel requests could select the same free consumable records | Process-local lock around fresh read-check-debit-credit transfer sequence and unit allocation | Prevents same-process concurrent exits/transfers from selecting the same GLPI units |
| Rate limiting | Shared mutable dictionary without synchronization or cleanup | Lock-protected updates and periodic expired-key cleanup | Avoids concurrent update races and unbounded stale-key growth |
| Request concurrency | Unbounded thread creation | Bounded worker pool (32 default; configurable 4–128) | Back-pressure under load rather than unbounded thread growth |
| Network timeouts | Hard-coded timeouts | Configurable GLPI and AI timeouts | Predictable upper bounds and simpler tuning |

## Configuration

New `.env` settings (defaults shown):

- `GLPI_SESSION_TTL=900`: session reuse period in seconds; application refreshes after a GLPI 401 regardless.
- `GLPI_READ_CACHE_TTL=8`: short cache period for paginated GLPI stock data. Set to `0` to disable.
- `GLPI_HTTP_TIMEOUT=8`: per-request GLPI timeout in seconds.
- `AI_HTTP_TIMEOUT=40`: agent/tool-call AI timeout.
- `AI_HELPER_TIMEOUT=25`: helpdesk helper AI timeout.
- `MAX_REQUEST_WORKERS=32`: maximum concurrent WSGI request threads (bounded to 4–128).

A direct change made in GLPI may take up to the stock cache TTL to appear in the portal. Successful mutations made through the portal invalidate the snapshot immediately.

## Regression and validation

- `python -m py_compile app.py`: passed.
- `python -m pytest -q tests`: 54 tests passed; `python -m unittest discover -s tests`: 54 tests passed (including session reuse/refresh, read-cache behavior, database initialization, WAL/index setup, and concurrent health requests).
- `node --check` on `static/app.js`, `static/magasin.js`, `static/agents.js`, and `static/magasin-login.js`: passed.
- Existing access-control, session-isolation, stock movement, transfer approval, ticket, and AI-helper unit tests remain green.

A local synthetic microbenchmark ran 3,000 `GET /api/health` requests against a temporary SQLite database in three runs. V12 measured 0.305–0.313 ms/request; V13 measured 0.055–0.063 ms/request (approximately 80% lower for this local health-request path). This benchmark isolates local request/SQLite initialization overhead; it does not include network calls and must not be presented as end-to-end GLPI latency. The tests use a fake GLPI implementation and do not establish real-world GLPI latency, the installed GLPI version's session expiry policy, provider AI response times, or production load capacity.

## Operational limits and remaining work

1. The built-in WSGI server remains a development server. For real faculty use, deploy behind Apache/Nginx with HTTPS and a production WSGI server/service manager; do not expose the development server directly.
2. The GLPI stock endpoints still paginate at the existing application cap (2,000 rows per resource). Validate the cap against the faculty's actual inventory volume before onboarding large data sets.
3. The cache, GLPI session, and stock-write lock are process-local. Multiple application workers/processes will each maintain their own session and stock cache; portal writes invalidate only the current process cache. For multi-process deployment, use a shared cache or a conservative TTL plus explicit invalidation strategy.
4. No real GLPI server or AI provider credentials were available in this environment, so end-to-end integration and network latency percentiles remain unmeasured. The included local health microbenchmark is not a substitute.
5. Add production telemetry before rollout: request latency by route, GLPI call duration/status, AI call duration/status, SQLite busy/locked events, worker saturation, and cache hit/miss counters. Do not log API tokens, passwords, or ticket contents.
6. Consider a scheduled stock snapshot refresh/background refresh if the portal grows; keep the request path responsive and do not allow stale data to authorize stock transfers. Transfer approval must continue to re-check current GLPI availability immediately before execution.

## Security review notes

- The seven-stock authorization checks and admin-only transfer approval paths were not relaxed by these performance changes.
- Stock mutations bypass the short read cache for availability checks; the complete transfer read-check-debit-credit sequence is serialized within one application process.
- Session tokens remain server-side and are not returned to browsers.
- GLPI session refresh is attempted once on HTTP 401; other API errors retain their existing handling.
- Rate limiting remains process-local. It is not a distributed brute-force defense across multiple WSGI processes; enforce network-level controls and consider a shared limiter before horizontal scaling.
- WAL is appropriate for a local SQLite file on a local filesystem; do not place the database on an unsupported network share.

## Skill methodology applied

- Trail of Bits `audit-context-building`: mapped the request flow and dependencies before changing the database, GLPI, and stock paths.
- Trail of Bits `differential-review`: prioritized authentication/session handling, external calls, stock value-transfer paths, blast radius, and regression tests.
- Best Skills by LinklyAI (2026-12-04 snapshot) was consulted for candidate discovery. Its broad `grill-with-docs` bundle appeared at rank 11 (WIS 62.5, coverage C), but its published trust signal was low (0.2) and it was not backend-performance-specific, so it was not installed. Popularity scores were treated as discovery signals, not as a security certification.



## Review limitations

The supplied ZIP has no `.git` directory, so the V12-to-V13 review used a direct source diff rather than `git blame` or commit-history analysis. Static analysis tools such as Ruff and Bandit were not installed in the execution environment; syntax checks, unit tests, focused code inspection, and regression tests were used instead.
