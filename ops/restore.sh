#!/usr/bin/env bash
set -euo pipefail
file=${1:?Pass a dump created by make backup}
sha256sum -c "$file.sha256"
target="restore_$(date -u +%Y%m%d%H%M%S)"
docker compose exec -T db createdb -U navigator "$target"
docker compose exec -T db pg_restore --exit-on-error --single-transaction --no-owner -U navigator -d "$target" <"$file"
docker compose exec -T db psql -U navigator -d "$target" -c 'select status,count(*) from runs group by status'
echo "Restored to $target. The active database has not changed."
