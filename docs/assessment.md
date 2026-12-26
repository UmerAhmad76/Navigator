# Engineering assessment

This is a component-by-component self-assessment of the submitted code. No independent reviewer has signed off. Scores are judgments on a ten-point scale. A score above nine would require repeatable production-like evidence, secure operation under failure, and independent validation. A passing fixture suite alone cannot establish that.

| Component | Score | Evidence and next requirement |
|---|---:|---|
| Browser execution | 7 | Real forms, pagination, capture, downloads, origin enforcement and label recovery. Needs broader site coverage, stronger postcondition checks and session lifecycle controls |
| NLP and ML | 5 | Deterministic TF-IDF, supervised element ranking, calibration and XGBoost comparison. Tiny English corpus, three intent categories, mostly synthetic element labels |
| API and storage | 7 | PostgreSQL integration, additive migration and tenant-scoped queries. SQLAlchemy Core covers the read repository, most writes remain psycopg. Needs stronger module boundaries and bounded history pagination |
| Worker and recovery | 7 | Locked claiming, schedules, generation checks, read resume and stale-write interruption. No atomic cross-site guarantee or multi-replica scheduler test |
| Security | 6 | Argon2id, JWT, refresh rotation, optional TOTP, MFA replay defense, roles, audit chains, internal networks. Needs enforced process sandbox, protected site credentials, least privilege, redaction and external review |
| Web client | 6 | Responsive React workflow editing and real evidence, policies, accounts and metrics. Limited notification, administration and artifact lifecycles, no independent accessibility audit |
| Tests | 7 | 26 passing Python tests and 91% statement coverage on the isolated PostgreSQL and remote Chromium harness. Three Vitest tests. Limited UI unit coverage and no sustained stress or chaos test |
| Operations | 6 | Compose limits, health checks, archive tooling, CI and optional monitoring configuration. Needs restore drills on realistic data, profile verification, signed deployment and alerting |
| Documentation | 7 | Setup, API, schema, threat limitations and migration procedure. Needs a fresh operator walkthrough and tested production runbooks |

## Measurement conditions

The host reported Ubuntu 24.04 and 3918 MiB RAM with swap. The original Compose application remained running. The isolated navverify project used PostgreSQL 16, Redis 7, mounted source and a test image derived from the previous local image with additional Python packages. Tests used generated PostgreSQL schemas and one Playwright protocol server. The fixture origins in that harness shared a local HTTP server. The release Compose file assigns separate hostnames.

- See coverage.txt for the measured line counts. Coverage used greenlet and thread tracing. This is statement coverage, excluding frontend and Compose. Neither branch coverage nor 90% coverage of each module is established.
- The eight records in benchmark.json came from test_regressions. The test synchronously invoked the benchmark task through the API and read the saved report. These scenarios cover supported reads, blocked and approved requests, changed controls and an unsupported instruction. Timings include browser startup with concurrent build activity. Do not extrapolate throughput.
- The Ledger test exercises read, table, form input, click, assertion, plain text upload, download, synonym matching and two pages. Recovery tests simulate a lost lease in the database and prove that a saved read output survives and an uncertain write stays interrupted.
- The migration regression recreates the supplied legacy schema, inserts a sentinel run and binary evidence, enables review, upgrades twice, and checks the preserved records. It does not modify the operator's existing PostgreSQL data.
- TypeScript and Vite built successfully. Vite emitted module directive warnings. npm audit found three issues in the initial test dependencies. After upgrading Vitest and Vite it reported zero.
- Unslop and Impeccable were absent from the available skills, the searched Linux home and the Windows user skill directories checked. DESIGN.md guided the styling. No claim of using those skills is made.
- Optional MLflow, backup scheduling, observability profiles, external sites, GitHub-hosted Actions and a production deployment have not been verified. This release is for development use.

## Release image checks

Built the runtime and Node assets with Docker Compose. Compared the running API source and frontend HTML hashes against the final workspace. All seven default services passed their health checks in a separate navcheck Compose project. The worker needed a retry during startup. This does not establish a peak memory budget for all workloads.

The packaged browser script passed against the release API, worker, isolated Playwright server and separate Depot and Ledger hostnames. It logged in, submitted a filtered inventory export, checked a capture and CSV, rejected a restock, checked for horizontal overflow at widths 1330 and 390, saved a template, approved and executed the Ledger read sequence and opened the model results. A pg_dump archive restored to a new database using pg_restore in a single transaction. Restored status counts were two Done and one Rejected. This was a test database with three runs.

The bounded load script used 40 authenticated GET /api/runs requests with four concurrent threads immediately before the browser test, on empty history. Median was 200.93 ms and nearest-rank p95 was 464.50 ms. All requests succeeded. This is a small local smoke test. It does not measure execution throughput, scalability or performance at larger history sizes.

All three models correctly classified the same 12 held-out phrases. Log losses were 0.1714 for the logistic baseline, 0.2431 for the sigmoid calibration candidate and 0.3361 for XGBoost. Calibration did not improve this sample. No claims about accuracy on other sites follow from this evaluation.

pip-audit reported no known vulnerabilities for the resolved requirements. The frontend audit after upgrades reported zero. These scans do not cover the optional tracking image, operating system packages or the full deployment.

The release container also passed make test against the separate Compose services. All 26 tests passed in 120.15 seconds with 91.38% Python statement coverage. One warning concerned the Starlette test client's use of httpx. The supplied coverage file is from this final pass.
