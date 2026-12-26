# Operations and architecture

## Topology

```mermaid
flowchart LR
 UI[React + TanStack + Zustand] -->|localhost HTTP and WS| A[FastAPI]
 A -->|SQLAlchemy Core reads and psycopg transactions| DB[(PostgreSQL 16)]
 A -->|benchmark job| R[(Redis)]
 B[Celery Beat] -->|poll every two seconds| R
 R --> W[Celery worker]
 W -->|claim, checkpoint, finish| DB
 W -->|Playwright protocol| C[Isolated Chromium container]
 C --> D[Depot]
 C --> L[Ledger]
 P[Prometheus] --> A
 G[Grafana] --> P
 A -. OTLP .-> J[Jaeger]
 T[CPU training] --> M[Joblib and evaluation JSON]
 T -. optional .-> F[MLflow SQLite]
```

FastAPI serves one same-origin bundle. TanStack Router uses hash routes, Query caches workspace and audit data, Zustand holds the draft, and the selected run receives event snapshots over WebSockets with polling fallback. Captures are JPEG frames at action boundaries. This is not continuous video. A run uses one fresh browser context. Cookies and storage live only for that run. An internal Playwright server receives no database credentials. Keep its port private. The targets network is internal. The control network connects the worker and test client to Playwright. Only the API and optional monitoring UIs publish loopback ports.

Run one integrated Beat scheduler. If adding workers, remove -B from all additional instances. The database queue uses SKIP LOCKED. Beat publishes short-lived dispatch triggers. Redis loss can delay dispatch, while run state remains in PostgreSQL. Benchmark jobs use the broker directly. Use one worker at a time on small WSL hosts. Compose ceilings are per container, not guaranteed aggregate RAM usage. Builds, test containers, page cache, Docker itself and other projects use additional memory.

## Database

```mermaid
erDiagram
 ACCOUNTS ||--o{ SESSIONS : authenticates
 RUNS ||--o{ EVENTS : records
 ACCOUNTS }o--o{ RUNS : workspace
 ACCOUNTS }o--o{ AUDIT : workspace
 SITES }o--o{ RUNS : governs
 TEMPLATES }o--o{ RUNS : snapshots
```

Only sessions to accounts and events to runs are physical foreign keys. Workspace associations are enforced by application queries. See migrations/001.sql for column-level DDL and indexes.

| Table | Purpose |
|---|---|
| runs | Tenant, instruction and frozen plan, unique optional submission token per tenant, due time, status, attempts, checkpoint, result, lifecycle timestamps |
| events | Ordered run labels and optional JPEG bytea |
| policy, rules | Legacy export flag and the current per-tenant flag |
| accounts, sessions | Tenant and name, Argon2id password hash, role, encrypted TOTP state, session ID, refresh digest, absolute expiry |
| sites, templates | Tenant and site switches, named workflow definitions |
| audit | Tenant, actor, action, time and chained HMAC |
| evaluations | Benchmark results by tenant |
| throttles | Expiring rate limit counters |

## API contract

Read /openapi.json for exact schemas. Write requests require Content-Type application/json, X-Navigator local and a same-origin browser. In scripts use a private cookie jar. Example for a test instance without MFA:

```bash
umask 077
jar=$(mktemp)
base=http://127.0.0.1:8070/api
read -rs -p 'Operator key ' password
printf '{"key":"%s"}' "$password" | curl -fsS -c "$jar" -H 'X-Navigator: local' -H 'Content-Type: application/json' --data-binary @- "$base/login"
unset password
curl -fsS -b "$jar" "$base/workspace"
curl -fsS -b "$jar" -H 'X-Navigator: local' -H 'Content-Type: application/json' --data '{"name":"Invoices","site":"Ledger","steps":[{"op":"read","target":"Balance"},{"op":"table","target":"Invoices"}]}' "$base/workflows"
curl -fsS -b "$jar" -H 'X-Navigator: local' -X POST "$base/logout"
unlink "$jar"
```

| Path under /api | Method and behavior |
|---|---|
| login | POST tenant, name, key and optional six-digit code. Defaults local and operator |
| refresh, logout, revoke | POST rotate the opaque refresh cookie, sign out, or revoke all other sessions |
| mfa | POST empty object to get a secret once per setup attempt. POST code to confirm. Requires authenticated session |
| accounts, audit | Admin POST credentials and role to provision. Admin GET verified history. Only local/operator can create another tenant's first admin |
| workspace | GET identity, site rules, templates, stats, evaluations, model comparison and admin account list |
| runs | GET most recent 200 or POST instruction and optional changed flag |
| workflows, templates | POST name, site and ordered steps. First creates a Review run, second saves a template |
| runs/{id}/approve, reject, cancel | POST one decision. Decisions expire after 30 minutes. Running cancellation is cooperative |
| events/{id}, frames/{event}, csv/{id} | GET evidence or completed inventory export |
| sites, policy?review=true | Admin POST name, enabled and writes or change inventory review |
| benchmark | Admin POST request for fixture benchmark. Reports appear in workspace after completion |

Outside /api, connect WS /live/{id} using the same access cookie and origin. GET /health checks database schema presence. GET /metrics exposes process and response counters, so restrict these paths at the reverse proxy. Errors include 401 expired session, 403 missing permission or policy, 409 stale decision or key conflict, 422 invalid payload and 429 throttle.

POST runs and workflows accept token as a UUID for idempotency and due as a timezone-aware timestamp. Keep one UUID across retries of the identical payload. A new key represents a new action. Delay only affects dispatch. Review must still happen within 30 minutes. Crashed reads are eligible for automatic recovery after five minutes, up to three attempts. Completed read outputs are reused after a fresh navigation. A read may see newer data. Potentially mutating stale runs become Interrupted. Check the actual site's receipt before resubmitting. Cancellation cannot undo an in-flight request. A browser side effect and a PostgreSQL transaction are not atomic.

## Authorized sites and action vocabulary

Set SITES to a JSON object mapping case-sensitive names to operator-approved HTTP(S) entry URLs. Keep Depot at http://portal:8899 for the supplied presets and tests. Configure other trusted internal service names on targets. Update both API and worker together. A changed URL invalidates the frozen workflow. Do not include credentials or tokens in URLs. Public internet access requires a separately reviewed egress proxy, DNS controls and additional browser hardening. Do not attach the browser directly to an unrestricted network.

| Step | Target and value |
|---|---|
| read | Accessible label or exact visible text, returns inner text |
| table | Accessible table name, up to 200 rows and 20 cells per row |
| fill, select | Field label and text or option value |
| click | Exact button or link name, then a confidence and margin checked recovery candidate |
| expect | Label and required substring |
| pages | Next control name and maximum 1–5 pages, collects table rows until disabled, fails on stalled pagination |
| upload | File input label and text to send as input.txt |
| download | Control label, reads UTF-8 output up to 64 KiB after transfer |

Maximum 24 steps. Interactions require both site permission and human review. All custom plans require review, including reads. Depot writes require review. Its inventory reads optionally require review. The same operator can request and approve. The role viewer can see the tenant's captures and results. Use separate tenants for different trust boundaries. Reserve admin for account and policy management. The operator role executes and reviews.

## Configuration and recovery

Use setup.sh for new deployments. DB_PASSWORD must be URL-safe. JWT_SECRET, VAULT_KEY, AUDIT_KEY and GRAFANA_PASSWORD are independently generated by setup. Back up the actual .env securely. Losing VAULT_KEY loses TOTP verification. Switching AUDIT_KEY breaks historical verification. Existing v2 deployments that used OPERATOR_KEY as a fallback must explicitly retain their old signing and encryption values before running setup. Set HTTPS=1 behind TLS and forward the correct Host and WebSocket upgrade. Do not expose the development stack directly.

Default database is navigator in navigator_pgdata. Preserve Compose project name, PostgreSQL major version and the old .env. Before migration, stop submissions, let Running work finish, record queued tasks, stop worker and API, archive the original source and run make backup. A new install can produce a valid empty dump. Migration 001 is additive and transactional. Legacy rows become tenant local and review_exports is imported. Verify run counts, samples, event byte lengths and export approval before letting the worker resume. For controlled upgrades use docker compose build api, make migrate, docker compose up -d --no-build api, then start worker after checks. The convenience setup resumes automatically.

Restore with make restore FILE=backups/name.dump. This validates the checksum, creates a separate restore_TIMESTAMP database and runs a single-transaction pg_restore. Do not point an old worker at the upgraded database. To roll back, stop new processes, keep the upgraded volume, restore the pre-upgrade archive, recover the matching source and secrets, and point the old DATABASE_URL to the restored database. Check pending work before restarting. NAV_DATABASE selects a restored database on v2. Backup scripts target the original navigator database, so adjust the source for a restored instance. No automated downgrade drops columns.

Enable daily archives with docker compose --profile backup up -d backup. The dumps volume stays on this host. Copy archives to encrypted off-host storage, verify restores, and define retention before production. Review volume growth from bytea captures and stored text regularly. make observe exposes Grafana at localhost:3070 and Jaeger at localhost:16686. Explore the provisioned Prometheus source with sum by (status) (rate(navigator_requests_total[5m])). Traces are optional. Stop extra services using docker compose --profile observe stop prometheus grafana traces. Remove the OTLP setting by recreating the API without it.

## Training

agent/train.py defines 36 English training phrases, 12 held-out phrases, and 420 synthetically labeled control pairs. TF-IDF unigrams and bigrams feed logistic regression. Three-fold sigmoid calibration and CPU XGBoost are evaluation candidates. The baseline remains active to preserve threshold behavior. Confidence is a model score, not a measured probability of task success. Token overlap, sequence similarity and a small synonym map support control matching. Custom workflows remain explicit.

Image training writes versioned-by-image joblib artifacts and JSON. Load trusted local artifacts only. Use make tracking to log seed, dataset sizes, accuracy, log loss and the evaluation file to local MLflow SQLite on the models volume. The training profile does not automatically deploy a candidate. Promote changes by rebuilding the runtime image, testing, and deploying the same image to API and worker. Never treat the small fixture benchmark as an estimate for unfamiliar websites.
