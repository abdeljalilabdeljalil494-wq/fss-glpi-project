# FSS Portal — technical audit and prioritized roadmap

**Audit date:** 2026-12-07
**Scope:** repository structure, runtime/deployment configuration, backend routing and persistence, frontend entry points, project documentation, and automated test suite. This is a source-based review; no institutional production environment or live GLPI credentials were available, so remote integration behavior is not certified.

## Executive summary

The repository is a functional pilot, not a greenfield project. It contains a Python WSGI backend, static French admin/user and magasinier interfaces, SQLite for portal-owned workflow state, a GLPI REST integration, an optional server-side AI integration, Docker deployment files, operations documentation, and a substantial automated test suite. The design deliberately keeps GLPI as the system of record for tickets and stock.

The strongest findings are the existing backend authorization boundaries, seven-store isolation, conservative handling of ambiguous external stock transfers, password/session hardening, response limits, and regression coverage. The most consequential defect found in this audit was a production Docker image configured for **two Gunicorn processes**, while stock-write locks, GLPI session/cache state, and rate limits are process-local. This contradicted the repository's own single-process deployment requirement and could undermine transfer serialization and cache invalidation. This was corrected in this phase to one threaded Gunicorn process and protected by a regression test.

The application should remain labelled a pilot until target-GLPI integration, privacy/AI approval, service ownership, deployment security, and restore/acceptance procedures are verified by FSS stakeholders.

## Existing architecture and data ownership

- **Backend:** `app.py`, dependency-free Python WSGI application; `wsgi.py` initializes SQLite for Gunicorn.
- **Frontend:** static HTML/CSS/JavaScript under `static/`, with a dedicated magasinier experience; `site/` is a separate informational GitHub Pages site.
- **Persistence:** SQLite stores application accounts and links, audit events, revoked sessions, settings, stock entity mappings, stock movement/event history, agent messages, and transfer workflow state. GLPI remains the source of truth for ticket and stock quantities.
- **Integrations:** server-side GLPI REST API v1 and optional OpenAI-compatible chat completion endpoint. The browser does not need integration credentials.
- **Current application roles:** `admin`, `technician`, and `user`. A magasinier is represented as a user assigned one stock entity, with a dedicated interface; it is not an elevated fourth role.
- **Deployment:** local threaded WSGI server and Docker/Gunicorn options; production requires HTTPS reverse proxy, secrets management, persistent SQLite storage, and one application process until shared coordination is introduced.

## Strengths observed

1. **Least-privilege checks are not frontend-only.** API routes enforce roles and assigned stock scope; regression tests cover cross-store access and restricted admin routes.
2. **External stock transfer failures are treated conservatively.** The saga records progress and sends potentially partial operations to human review rather than blindly retrying.
3. **Credential/session controls are above a minimal demo baseline.** Password hashes use PBKDF2-HMAC-SHA256; signed sessions support revocation/version invalidation; login throttling avoids a simple per-account lockout denial-of-service pattern.
4. **Input and request safeguards exist.** Body/time limits, JSON-only mutation requests, origin checks, security headers, bounded upstream responses, prepared SQLite statements, and CSV formula neutralization are implemented.
5. **Operational support exists.** Health/readiness endpoints, request IDs, SQLite backup helpers, deployment runbooks, and a clear institutional-readiness gate are present.
6. **Automated regression suite is meaningful.** The baseline suite has tests for authentication, store isolation, stock flows, transfers, tickets, AI tool boundaries, backups, HTTP hardening, and concurrency-sensitive behavior.

## Findings and risks

| Priority | Finding | Impact / evidence | Action |
|---|---|---|---|
| **P0 — fixed in this phase** | Docker production command started two Gunicorn workers despite process-local stock locks, GLPI session/read cache, and rate limits. | Cross-worker stock writes would not share serialization; one worker could retain a stale cache after another worker's write. The README and performance notes explicitly require one process. | Changed to one `gthread` process with bounded threads; added an automated deployment-config regression test. |
| **P0 — fixed in this phase** | The scheduled backup/agent-round loop started only from `python app.py`, not from the production Gunicorn entry point. | Docker production uses `wsgi:app`; automatic backups and scheduled rounds would therefore never run in that deployment mode. | `wsgi.py` now starts an idempotent background loop; tests cover Gunicorn startup and single-start behavior. |
| **P0 — release gate** | No live GLPI contract or end-to-end test is possible in this workspace. | Mocked tests cannot establish target GLPI version, permissions, entity mapping, API behavior, TLS, or real transfer semantics. | Stage against an approved GLPI instance and validate read, ticket create/update, stock issue/receipt, partial failure, and recovery before rollout. |
| **P0 — release gate** | Institutional service ownership, role mapping, AI data approval, and retention policy remain decisions for FSS. | `docs/Institutional_Readiness.md` documents these as unresolved. The application is not proof of official Faculty approval. | Obtain named owner and signed role/data-processing/retention/branding approvals; disable AI until approved. |
| **P1** | Throttling and coordination are process-local. | One process is safe for current in-process locks but rate limits reset on restart and do not aggregate across replicas. | Keep the one-process restriction. Before replicas or multiple workers, implement shared locks/cache/rate limiting and test competing transfers. Consider network-level rate limits meanwhile. |
| **P1** | Local account lifecycle and authentication remain application-managed. | No verified institutional SSO/MFA integration is present; joiner/mover/leaver processes depend on administrators. | Prefer an approved identity provider if available; otherwise document account verification, recovery, review, and deactivation procedures. |
| **P1** | Production security depends on deployment correctness. | Secure cookies depend on `APP_ENV=production`; proxy/origin behavior depends on correct trusted-proxy configuration; app is not intended for direct public exposure. | Validate TLS, proxy host/origin handling, firewall access, secret rotation, log handling, and least-privilege container/service configuration in staging. |
| **P1** | Backup existence does not demonstrate recoverability. | Scripts and SQLite backup support exist, but a production restore drill/RPO/RTO has not been evidenced. | Run a restore test from protected off-host backups and record owner, retention, recovery target, and result. |
| **P2** | Accessibility and real-user usability are not established by source inspection. | French-first responsive UI exists, but no browser automation, assistive-technology, keyboard-only, zoom, or staff acceptance results are recorded. | Conduct role-based usability and accessibility checks (keyboard, labels, contrast, zoom, mobile/tablet) with actual staff before rollout. |
| **P2** | A few project documents had become stale. | `docs/Architecture.md` described an earlier prototype and contradicted current auth, workflows, and AI tooling. | Replaced it with an implementation-aligned architecture and explicit current constraints. Keep this audit and update docs with future phases. |

## Prioritized development roadmap

### Phase 0 — safe pilot baseline (now / before any production exposure)
- [x] Align production process count with process-local consistency mechanisms.
- [x] Start scheduled backups/agent rounds from the Gunicorn entry point, once per process.
- [x] Add regression tests for single-process deployment and scheduled-task startup.
- [x] Correct the architecture document and record audit evidence/limits.
- [ ] Validate one-process startup, TLS/reverse proxy, secrets, persistent storage, and backup/restore in deployment staging.
- [ ] Run a live GLPI acceptance checklist with authorized test data and representative roles.

### Phase 1 — institutional release readiness
- Approve an explicit role-to-GLPI profile/entity matrix, account lifecycle, service ownership, support and escalation model.
- Approve AI provider/data categories/retention; keep AI disabled until the decision is documented.
- Complete privacy, security, accessibility, and operational reviews; test restoration and incident handling.
- Validate stock counts, movement audit expectations, storekeeper delegations, and manual reconciliation procedure with custodians.

### Phase 2 — measurable usability and quality improvements
- Run observed task testing with employees, storekeepers, technicians, and administrators; prioritize the top failure points.
- Add browser-level tests for the sign-in, request submission/status tracking, stock entry/issue, and error/empty states.
- Add accessible focus/error announcements and verify keyboard navigation/contrast where testing identifies gaps.
- Add repeatable live integration tests in a restricted staging environment; never use production records as fixtures.

### Phase 3 — scaling only when justified
- Introduce shared distributed coordination/cache/rate limiting only if measured traffic needs horizontal scale.
- Before enabling multiple processes/replicas, prove race safety for stock allocation and transfers, session behavior, migrations, and cache invalidation.
- Reassess SQLite versus a managed shared database only from measured operational requirements and a migration/backup plan; do not migrate speculatively.

## Changes made for the audit

- `Dockerfile`: production Gunicorn now uses one `gthread` worker process with 32 request threads, preserving process-local coordination while allowing concurrent requests.
- `app.py` and `wsgi.py`: added idempotent startup for the background scheduler used for scheduled backups and agent rounds; Gunicorn now starts it.
- `tests/test_deployment_config.py`: regression tests verify worker count, scheduled-task startup, and idempotent thread startup.
- `README-DOCKER.txt`: documented the single threaded production process.
- `docs/Architecture.md`: updated architecture, data ownership, role model, security controls, and known limits.
- `docs/Project_Audit_2026-12.md`: this audit and prioritized roadmap.

## Validation and remaining limitations

- Baseline before changes: `python -m unittest discover -s tests -v` — **92 tests passed**.
- Post-change: `python -m unittest discover -s tests -v` — **95 tests passed**.
- `python -m py_compile app.py wsgi.py tests/*.py` — passed.
- `node --check` for each JavaScript file in `static/` and `site/assets/` — passed.
- `git diff --check` — passed.
- No live GLPI server, AI credentials, institutional role roster, or production proxy was available. Their behavior remains unverified and must not be represented as tested.
