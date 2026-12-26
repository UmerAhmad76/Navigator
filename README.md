# Navigator

A CPU-only browser automation workbench for trusted local operators. PostgreSQL is the source of truth for runs, approvals and captures. The supplied sites are simulations. The browser has no public internet route in the default Compose deployment.

**Start with [the Ubuntu and WSL setup guide](START-HERE.md)**. Review [architecture, API, policies and recovery](docs/operations.md) and [verification and limitations](docs/assessment.md) before deploying. This is a development release.

## Quick start

Ubuntu 24.04, Docker Engine with the Compose v2 plugin, OpenSSL and Make are required. Use the original project name and volume on upgrade. Keep .env private. Build uses npm, PyPI, Debian and Playwright downloads. Runtime does not call a hosted model.

```bash
make setup
docker compose ps
make test
make benchmark
```

Open http://localhost:8070 with local / operator and the private OPERATOR_KEY. Configure TOTP in Settings. The operator key initializes a password hash at first login. Changing the variable later does not change the stored password.

On Run desk try “Export stock below 10”, “Read dashboard summary”, or “Restock KB-101 with 8 units”. Toggle changed labels for the recovery fixture. In Workflow builder send the Ledger example for review, inspect its exact actions and approve it. Site rules must permit interactions for pagination, clicking, files and form fields. Save a named template before leaving if you need it later. Names are unique within the workspace. Saving the same name replaces that template. Approved run plans are separate snapshots.

| Command | Purpose |
|---|---|
| make setup | Build, prepare secrets, stop legacy application processes, back up PostgreSQL, apply migrations, start services |
| make up / make down | Start or stop the stack, retaining named volumes |
| make test | Pytest with greenlet-aware coverage and isolated schemas, requires running infrastructure |
| make benchmark | Execute eight fixed Depot scenarios and print JSON |
| make train | Repeat deterministic training in a temporary container |
| make tracking | Optional MLflow training with persistent artifacts |
| make e2e | Writes sample runs, saves an example template and approves a local read. Only use in a fresh test project |
| make load | 40 reads, four threads against a test project without MFA |
| make observe | Optional Prometheus, Grafana and Jaeger |
| make backup / make restore FILE=backups/NAME.dump | Archive current navigator database or restore to a new database |
| make migrate / make logs | Upgrade the configured database or tail logs |

The frontend can also be checked from web with Node 22, npm ci, npm test and npm run build. Use FastAPI to serve the production bundle. The API schema is generated at /openapi.json. Swagger defaults use a CDN and cannot add the custom write header automatically. See the API guide for local examples.
