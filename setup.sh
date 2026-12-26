#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
docker compose version
docker info >/dev/null
umask 077
if [[ ! -e .env ]]; then
  printf 'DB_PASSWORD=%s\nOPERATOR_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" >.env
fi
for name in JWT_SECRET VAULT_KEY AUDIT_KEY GRAFANA_PASSWORD; do
  if ! grep -q "^${name}=" .env; then printf '\n%s=%s\n' "$name" "$(openssl rand -hex 32)" >>.env; fi
done
chmod 600 .env
docker compose config --quiet
docker compose build api
docker compose up -d --no-build --wait db redis
docker compose stop api worker
bash ops/backup.sh
docker compose up -d --no-build --wait
docker compose ps
echo 'Open http://localhost:8070. Use workspace local and account operator. Find OPERATOR_KEY in your private .env.'
