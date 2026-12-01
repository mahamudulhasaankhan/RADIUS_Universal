#!/bin/bash
# Back up the RADIUS database, FreeRADIUS config, service units and secrets.
# Installed by deploy.sh as /usr/local/sbin/radius-manager-backup (root cron).
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/radius-manager}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
ENV_FILE="${ENV_FILE:-/opt/radius_manager/.env}"
CRED_FILE="${CRED_FILE:-/root/deployment_credentials.txt}"

[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }
[[ -f "$ENV_FILE" ]] || { echo "missing $ENV_FILE"; exit 1; }

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

FR_CONF_DIR="${FR_CONF_DIR:-$(ls -d /etc/freeradius/[0-9]* 2>/dev/null | sort -V | tail -n1)}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
chmod 700 "$WORK"

MYSQL_PWD="${DJANGO_DB_PASSWORD:?}" mysqldump --single-transaction --no-tablespaces --routines --triggers \
  -h "${DJANGO_DB_HOST:-localhost}" \
  -P "${DJANGO_DB_PORT:-3306}" \
  -u "${DJANGO_DB_USER:?}" \
  "${DJANGO_DB_NAME:?}" | gzip -9 > "$WORK/radius.sql.gz"

CONFIG_PATHS=(
  "etc/apache2/sites-available/radius.conf"
  "etc/systemd/system/gunicorn.service"
  "etc/mysql/mysql.conf.d/timezone.cnf"
)
if [[ -n "$FR_CONF_DIR" ]]; then
  CONFIG_PATHS+=("${FR_CONF_DIR#/}")
fi

tar -C / -czf "$WORK/config.tar.gz" "${CONFIG_PATHS[@]}" 2>/dev/null || \
  echo "warning: some config paths were missing" >&2

install -d -m 700 "$BACKUP_DIR"
tar -C "$WORK" -czf "$BACKUP_DIR/radius-${STAMP}.tar.gz" .
chmod 600 "$BACKUP_DIR/radius-${STAMP}.tar.gz"

if [[ -f "$CRED_FILE" ]]; then
  tar -czf "$BACKUP_DIR/secrets-${STAMP}.tar.gz" "$CRED_FILE" "$ENV_FILE"
  chmod 600 "$BACKUP_DIR/secrets-${STAMP}.tar.gz"
fi

find "$BACKUP_DIR" -type f -name '*.tar.gz' -mtime +"$RETENTION_DAYS" -delete
echo "backup complete: $BACKUP_DIR/radius-${STAMP}.tar.gz"
