#!/bin/sh
set -eu

while true; do
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    file="/backups/anar-${stamp}.dump"
    if pg_dump --format=custom --no-owner --no-acl --host=db --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --file="$file"; then
        find /backups -type f -name 'anar-*.dump' -mtime +14 -delete
    else
        rm -f "$file"
        echo "PostgreSQL backup failed" >&2
    fi
    sleep 86400
done
