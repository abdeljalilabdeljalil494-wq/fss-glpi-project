# FSS GLPI — V15 Integration Configuration & Validation

Date: 2026-12-05
Baseline: V14 Maximum Reliability

## Changes

1. Added GLPI REST V1 authentication through either `GLPI_USER_TOKEN` or `GLPI_USERNAME` + `GLPI_PASSWORD` using HTTP Basic authentication. A User-Token takes precedence when both methods are configured.
2. Made `GLPI_APP_TOKEN` optional, and include it only when configured. GLPI may still require it if the API client settings enforce an application token.
3. Updated GLPI session fingerprinting to account for the selected authentication material without retaining raw credentials as a cache key.
4. Updated readiness and scheduled-round prerequisites to recognize username/password authentication.
5. Updated `check_glpi.py` to check either authentication mode and diagnose login/password authentication being disabled.
6. Configured Groq's OpenAI-compatible Chat Completions endpoint and a tool-capable model in the test environment template.

## Test environment file

A separate `.env.local-test` accompanies the ZIP. It contains the credentials supplied for this test and is intentionally excluded from the project ZIP and Git. It uses `http://glpi.local`, based on the WAMP address previously used for this project. Copy it to `.env` locally after backing up any existing `.env`.

Do not commit, upload, or deploy this test environment file. HTTP Basic authentication over HTTP is not encrypted. The GLPI `glpi/glpi` credential is a default-style test credential and must be replaced before any shared or production use. Rotate the Groq key after the test because it was shared in the chat.

## Automated checks

- `python -m pytest -q tests`: **69 passed**.
- `python -m unittest discover -s tests -q`: **69 passed**.
- `python -m py_compile app.py check_glpi.py`: passed.
- `node --check` for every `static/*.js`: passed.
- Added unit coverage for Basic Auth without User-Token/App-Token and for Groq-compatible chat requests containing function tools.
- ZIP content validation is performed after packaging.

## Live connectivity results

Live Groq and GLPI calls could not be completed from the current execution environment because outbound DNS resolution fails (`Temporary failure in name resolution`). `check_glpi.py` confirmed the supplied configuration was loaded and the URL syntax was valid, then stopped at DNS resolution for `glpi.local`. The Groq `/models` request failed at DNS before reaching the provider. These are environment/network blockers, not evidence that either credential is valid or invalid.

Run `python check_glpi.py` from the Windows/WAMP machine that resolves `glpi.local`. Expected success steps are `initSession`, `getFullSession`, entities, and ticket search. If GLPI reports credentials login disabled, generate a GLPI User-Token or enable credentials authentication for the isolated test. If it reports a missing/wrong App-Token, configure one in GLPI and set `GLPI_APP_TOKEN`.

## Known scope limits

- GLPI stock movements remain unverified against the actual installed GLPI stock module. This integration patch only adds authentication compatibility; it does not claim stock API compatibility.
- The selected Groq model and endpoint configuration are unit-tested with a mocked HTTP response; provider-side authentication and inference have not been verified live in this environment.
- Replace default credentials, switch GLPI to HTTPS, rotate the exposed key, and use a dedicated least-privilege GLPI service account before any shared pilot.
