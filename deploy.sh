#!/usr/bin/env bash
set -Eeuo pipefail

# FastAPI + PostgreSQL + FreeRADIUS + nginx installer.
# Usage: sudo bash ./deploy.sh

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_SRC="$ROOT/app_fastapi"
APP_ROOT=/opt/radius_manager
ENV_FILE="$APP_ROOT/.env"
CRED_FILE=/root/deployment_credentials.txt
DB_NAME="${PG_DB:-radius}"
DB_USER="${PG_USER:-radius}"
DB_HOST="${PG_HOST:-localhost}"
DB_PORT="${PG_PORT:-5432}"
RADIUS_STALE_MINUTES="${RADIUS_STALE_MINUTES:-30}"
[[ "$RADIUS_STALE_MINUTES" =~ ^[0-9]+$ ]] && (( RADIUS_STALE_MINUTES >= 1 && RADIUS_STALE_MINUTES <= 10080 )) || { echo "Invalid RADIUS_STALE_MINUTES" >&2; exit 1; }

log() { printf '[radius-manager] %s\n' "$*"; }
die() { log "ERROR: $*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "Run with sudo/root."
[[ -f "$APP_SRC/app/main.py" && -f "$APP_SRC/requirements.txt" ]] || die "Run from repository root; app_fastapi missing."
[[ "$DB_NAME" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "Invalid PG_DB."
[[ "$DB_USER" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "Invalid PG_USER."
command -v systemctl >/dev/null || die "systemd required."

if [[ -x /usr/local/sbin/radius-manager-backup ]]; then
  log "Creating pre-deploy backup..."
  /usr/local/sbin/radius-manager-backup
fi

export DEBIAN_FRONTEND=noninteractive
log "Installing system packages..."
apt-get update -y
apt-get install -y postgresql postgresql-contrib libpq-dev freeradius freeradius-postgresql freeradius-utils nginx python3 python3-venv python3-pip openssl curl

FR_CONF_DIR="$(find /etc/freeradius -mindepth 1 -maxdepth 1 -type d -regex '.*/[0-9]+\.[0-9]+' | sort -V | tail -n1)"
[[ -n "$FR_CONF_DIR" ]] || die "FreeRADIUS config directory not found."

PG_APP_PASSWORD="${PG_APP_PASSWORD:-}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-}"
if [[ -f "$CRED_FILE" ]]; then
  [[ -n "$PG_APP_PASSWORD" ]] || PG_APP_PASSWORD="$(awk -F': *' '/^\[PostgreSQL application DB\]/{f=1;next} /^\[/{f=0} f&&/^password/{print $2;exit}' "$CRED_FILE")"
  [[ -n "$ADMIN_PASSWORD" ]] || ADMIN_PASSWORD="$(awk -F': *' '/^\[FastAPI Admin\]/{f=1;next} /^\[/{f=0} f&&/^password/{print $2;exit}' "$CRED_FILE")"
fi
PG_APP_PASSWORD="${PG_APP_PASSWORD:-$(openssl rand -hex 32)}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-$(openssl rand -hex 32)}"
ADMIN_SECRET="$(openssl rand -hex 48)"

log "Preparing PostgreSQL..."
systemctl enable --now postgresql
runuser -u postgres -- psql -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='${DB_USER}') THEN
  CREATE ROLE ${DB_USER} LOGIN PASSWORD '${PG_APP_PASSWORD}';
 ELSE
  ALTER ROLE ${DB_USER} WITH LOGIN PASSWORD '${PG_APP_PASSWORD}';
 END IF;
END
\$\$;
SELECT 'CREATE DATABASE ${DB_NAME} OWNER ${DB_USER}' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='${DB_NAME}')\gexec
ALTER DATABASE ${DB_NAME} OWNER TO ${DB_USER};
ALTER DATABASE ${DB_NAME} SET timezone TO 'Asia/Dhaka';
SQL

SCHEMA="$FR_CONF_DIR/mods-config/sql/main/postgresql/schema.sql"
[[ -r "$SCHEMA" ]] || die "PostgreSQL FreeRADIUS schema missing."
if ! runuser -u postgres -- psql -d "$DB_NAME" -Atc "SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='radcheck'" | grep -q 1; then
  runuser -u postgres -- psql -d "$DB_NAME" -v ON_ERROR_STOP=1 -f "$SCHEMA"
fi
runuser -u postgres -- psql -d "$DB_NAME" -v ON_ERROR_STOP=1 <<SQL
ALTER TABLE nas ADD COLUMN IF NOT EXISTS device_group varchar(64);
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO ${DB_USER};
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO ${DB_USER};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO ${DB_USER};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO ${DB_USER};
SQL

log "Deploying FastAPI app..."
systemctl stop radius-manager.service 2>/dev/null || true
install -d -o root -g www-data -m 0750 "$APP_ROOT"
tar --exclude='.venv' --exclude='__pycache__' --exclude='.pytest_cache' -C "$APP_SRC" -cf - . | tar -C "$APP_ROOT" -xf -
python3 -m venv --clear "$APP_ROOT/.venv"
"$APP_ROOT/.venv/bin/python" -m pip install --upgrade pip
"$APP_ROOT/.venv/bin/pip" install -r "$APP_ROOT/requirements.txt"
cat >"$ENV_FILE" <<EOF
DATABASE_URL=postgresql+psycopg://${DB_USER}:${PG_APP_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}
ADMIN_USER=admin
ADMIN_PASS=${ADMIN_PASSWORD}
ADMIN_SECRET=${ADMIN_SECRET}
COOKIE_SECURE=1
RADIUS_STALE_MINUTES=${RADIUS_STALE_MINUTES}
DEBUG=0
EOF
chown root:www-data "$ENV_FILE"; chmod 0640 "$ENV_FILE"
chown -R root:www-data "$APP_ROOT"
chmod -R g+rX,o-rwx "$APP_ROOT"
chmod 0640 "$ENV_FILE"
set -a; . "$ENV_FILE"; set +a
runuser -u www-data -- bash -c "cd '$APP_ROOT' && '$APP_ROOT/.venv/bin/alembic' -c alembic.ini upgrade head"
runuser -u www-data -- bash -c "cd '$APP_ROOT' && set -a && . ./.env && set +a && '$APP_ROOT/.venv/bin/python' -m app.maintenance backfill-radcheck --apply"

log "Configuring FreeRADIUS PostgreSQL module..."
cp -a "$ROOT/freeradius/." "$FR_CONF_DIR/"
SQLCONF="$FR_CONF_DIR/mods-available/sql"
sed -i -E 's/^[[:space:]]*dialect[[:space:]]*=.*/       dialect = "postgresql"/' "$SQLCONF"
sed -i -E 's/^[[:space:]]*port[[:space:]]*=.*/\tport = 5432/' "$SQLCONF"
sed -i -E "s/^[[:space:]]*login[[:space:]]*=.*/\tlogin = \"${DB_USER}\"/" "$SQLCONF"
sed -i -E "s/^[[:space:]]*password[[:space:]]*=.*/\tpassword = \"${PG_APP_PASSWORD}\"/" "$SQLCONF"
sed -i -E "s/^[[:space:]]*radius_db[[:space:]]*=.*/\tradius_db = \"${DB_NAME}\"/" "$SQLCONF"
sed -i -E 's/^[[:space:]]*#?[[:space:]]*read_clients[[:space:]]*=.*/read_clients = yes/' "$SQLCONF"
ln -sfn ../mods-available/sql "$FR_CONF_DIR/mods-enabled/sql"
chown -R freerad:freerad "$FR_CONF_DIR"

install -m 0644 "$ROOT/deploy/radius-manager.service" /etc/systemd/system/radius-manager.service
systemctl daemon-reload; systemctl enable radius-manager.service

log "Configuring nginx TLS..."
install -d -o root -g www-data -m 0750 /etc/ssl/radius-manager
if [[ ! -s /etc/ssl/radius-manager/cert.pem || ! -s /etc/ssl/radius-manager/key.pem ]]; then
  openssl req -x509 -nodes -days 825 -newkey rsa:3072 -keyout /etc/ssl/radius-manager/key.pem -out /etc/ssl/radius-manager/cert.pem -subj "/CN=$(hostname -f 2>/dev/null || hostname)" >/dev/null 2>&1
fi
chown root:www-data /etc/ssl/radius-manager/{key.pem,cert.pem}; chmod 0640 /etc/ssl/radius-manager/key.pem; chmod 0644 /etc/ssl/radius-manager/cert.pem
cat >/etc/nginx/sites-available/radius-manager <<'NGINX'
server {
 listen 80 default_server;
 listen [::]:80 default_server;
 server_name _;
 return 301 https://$host$request_uri;
}
server {
 listen 443 ssl default_server;
 listen [::]:443 ssl default_server;
 server_name _;
 ssl_certificate /etc/ssl/radius-manager/cert.pem;
 ssl_certificate_key /etc/ssl/radius-manager/key.pem;
 ssl_protocols TLSv1.2 TLSv1.3;
 client_max_body_size 10m;
 location / {
  proxy_pass http://127.0.0.1:8000;
  proxy_http_version 1.1;
  proxy_set_header Host $host;
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;
  proxy_read_timeout 120s;
 }
}
NGINX
ln -sfn ../sites-available/radius-manager /etc/nginx/sites-enabled/radius-manager
[[ ! -L /etc/nginx/sites-enabled/default ]] || rm -f /etc/nginx/sites-enabled/default
nginx -t; systemctl enable nginx

cat >"$CRED_FILE" <<EOF
[PostgreSQL application DB]
database: ${DB_NAME}
user: ${DB_USER}
password: ${PG_APP_PASSWORD}
host: ${DB_HOST}
port: ${DB_PORT}

[FastAPI Admin]
username: admin
password: ${ADMIN_PASSWORD}
EOF
chmod 0600 "$CRED_FILE"
install -m 0750 -o root -g root "$ROOT/deploy/backup.sh" /usr/local/sbin/radius-manager-backup
install -d -o root -g root -m 0750 /var/log/radius-manager
BACKUP_CRON='30 2 * * * /usr/local/sbin/radius-manager-backup >> /var/log/radius-manager/backup.log 2>&1'
STALE_CRON="*/15 * * * * cd ${APP_ROOT} && set -a && . ./.env && set +a && ${APP_ROOT}/.venv/bin/python -m app.maintenance close-stale-sessions --minutes ${RADIUS_STALE_MINUTES} --apply >> /var/log/radius-manager/stale-cleanup.log 2>&1"
( crontab -l 2>/dev/null | grep -v 'close_stale_sessions' | grep -v 'close-stale-sessions' | grep -v 'radius-manager-backup' || true; echo "$STALE_CRON"; echo "$BACKUP_CRON" ) | crontab -

log "Restarting services..."
systemctl restart postgresql
systemctl restart radius-manager.service
systemctl restart nginx
for attempt in 1 2 3; do
  systemctl restart freeradius && break
  [[ $attempt -lt 3 ]] || die "FreeRADIUS failed to restart; check journalctl -u freeradius."
  sleep 2
done
sleep 2
systemctl is-active --quiet radius-manager.service || die "FastAPI failed; check journalctl -u radius-manager."
systemctl is-active --quiet freeradius || die "FreeRADIUS failed; check journalctl -u freeradius."
systemctl is-active --quiet nginx || die "nginx failed; check journalctl -u nginx."
curl -kfsS https://127.0.0.1/healthz >/dev/null || die "Health check failed."
log "Install complete. Credentials are in /root/deployment_credentials.txt (not printed)."
log "Portal: https://<server-ip>/; RADIUS UDP: 1812 auth and 1813 accounting."
log "Firewall is not changed automatically; open only required ports."
