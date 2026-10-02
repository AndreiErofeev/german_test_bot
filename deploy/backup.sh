#!/usr/bin/env bash
# Nightly Postgres dump on the VPS, kept 14 days (issue #2). Run by
# /etc/cron.d/german_test_bot-backup (installed by setup-server.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
BACKUP_DIR=/var/backups/german_test_bot
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
umask 077
target="$BACKUP_DIR/$(date -u +%Y-%m-%dT%H%M%SZ).dump"
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$target.tmp"
mv "$target.tmp" "$target"
find "$BACKUP_DIR" -name '*.dump' -mtime +14 -delete
echo "backup ok: $target"
