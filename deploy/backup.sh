#!/usr/bin/env bash
# Root-only backup: PostgreSQL data + runtime configuration/secrets.
set -Eeuo pipefail
BACKUP_DIR="${BACKUP_DIR:-/var/backups/radius-manager}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
ENV_FILE="${ENV_FILE:-/opt/radius_manager/.env}"
CRED_FILE="${CRED_FILE:-/root/deployment_credentials.txt}"
[[ $EUID -eq 0 ]] || { echo 'must run as root' >&2; exit 1; }
[[ -r "$ENV_FILE" ]] || { echo "missing $ENV_FILE" >&2; exit 1; }
set -a; . "$ENV_FILE"; set +a
[[ -n "${DATABASE_URL:-}" ]] || { echo 'DATABASE_URL missing' >&2; exit 1; }
read -r PGHOST PGPORT PGUSER PGPASSWORD PGDATABASE < <(
  python3 - <<'PY'
import os
from urllib.parse import urlparse, unquote
u=urlparse(os.environ['DATABASE_URL'])
print(unquote(u.hostname or 'localhost'), u.port or 5432, unquote(u.username or ''), unquote(u.password or ''), (u.path or '').lstrip('/'))
PY
)
export PGHOST PGPORT PGUSER PGPASSWORD PGDATABASE
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
chmod 0700 "$WORK"
pg_dump --no-owner --no-acl --format=custom --file="$WORK/radius.dump" "$PGDATABASE"
CONFIG_PATHS=(
  etc/nginx/sites-available/radius-manager
  etc/systemd/system/radius-manager.service
  etc/ssl/radius-manager
)
FR_CONF_DIR="$(find /etc/freeradius -mindepth 1 -maxdepth 1 -type d -regex '.*/[0-9]+\.[0-9]+' | sort -V | tail -n1)"
[[ -z "$FR_CONF_DIR" ]] || CONFIG_PATHS+=("${FR_CONF_DIR#/}")
tar -C / -czf "$WORK/config.tar.gz" "${CONFIG_PATHS[@]}" 2>/dev/null || echo 'warning: some config paths were missing' >&2
install -d -m 0700 "$BACKUP_DIR"
tar -C "$WORK" -czf "$BACKUP_DIR/radius-${STAMP}.tar.gz" .
chmod 0600 "$BACKUP_DIR/radius-${STAMP}.tar.gz"
if [[ -f "$CRED_FILE" ]]; then
  tar -czf "$BACKUP_DIR/secrets-${STAMP}.tar.gz" "$CRED_FILE" "$ENV_FILE"
  chmod 0600 "$BACKUP_DIR/secrets-${STAMP}.tar.gz"
fi
find "$BACKUP_DIR" -type f -name '*.tar.gz' -mtime "+$RETENTION_DAYS" -delete
echo "backup complete: $BACKUP_DIR/radius-${STAMP}.tar.gz"
