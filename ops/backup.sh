#!/usr/bin/env bash
set -euo pipefail
umask 077
mkdir -p backups
file="backups/navigator-$(date -u +%Y%m%dT%H%M%S)-$$.dump"
docker compose exec -T db pg_dump -U navigator -Fc navigator > "$file.tmp"
docker compose exec -T db pg_restore -l < "$file.tmp" >/dev/null
mv "$file.tmp" "$file"
sha256sum "$file" > "$file.sha256"
echo "Verified archive index and wrote $file"
