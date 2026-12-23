#!/bin/sh
set -eu

: "${MINIAPP_DATABASE_URL:?Set MINIAPP_DATABASE_URL to a local PostgreSQL connection string}"
BACKUP_DIR="${BACKUP_DIR:-backups}"
mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="$BACKUP_DIR/anar-$stamp.dump"

pg_dump --format=custom --no-owner --no-acl --dbname "$MINIAPP_DATABASE_URL" --file "$file"
printf 'Created PostgreSQL backup: %s\n' "$file"
