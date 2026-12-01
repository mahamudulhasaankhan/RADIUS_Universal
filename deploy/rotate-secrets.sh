#!/bin/bash
# Rotate the Django SECRET_KEY and the MySQL application password used by
# Django and FreeRADIUS. Run as root on the server:
#
#   sudo bash deploy/rotate-secrets.sh
#
# What it does:
#   1. Generates a new 24-char DB password + 50-char SECRET_KEY.
#   2. Updates the MySQL user, /opt/radius_manager/.env, FreeRADIUS sql module
#      and /root/deployment_credentials.txt.
#   3. Restarts gunicorn + freeradius and checks /healthz.
#
# NOTE: rotating SECRET_KEY invalidates existing Django admin sessions
# (users simply log in again). RADIUS end-user logins are unaffected.
set -euo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }

ASSUME_YES=0
[[ "${1:-}" == "--yes" ]] && ASSUME_YES=1

PROJECT_ROOT="${PROJECT_ROOT:-/opt/radius_manager}"
ENV_FILE="${ENV_FILE:-$PROJECT_ROOT/.env}"
CRED_FILE="${CRED_FILE:-/root/deployment_credentials.txt}"
FR_CONF_DIR="${FR_CONF_DIR:-$(ls -d /etc/freeradius/[0-9]* 2>/dev/null | sort -V | tail -n1)}"
SQLCONF="$FR_CONF_DIR/mods-available/sql"

gen_pass() {
  # `tr | head` gets SIGPIPE; disable pipefail inside the subshell so
  # `set -o pipefail` cannot abort the rotation silently.
  local len="${1:-32}"
  ( set +o pipefail; tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$len" )
}

[[ -f "$ENV_FILE" ]] || { echo "missing $ENV_FILE — run deploy.sh first"; exit 1; }

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

NEW_DB_PASS="$(gen_pass 24)"
NEW_SECRET="$(gen_pass 50)"

echo "About to rotate:"
echo "  - Django SECRET_KEY"
echo "  - MySQL password for '${DJANGO_DB_USER}'"
echo "Services gunicorn + freeradius will be restarted."
if [[ "$ASSUME_YES" -ne 1 ]]; then
  read -r -p "Continue? [y/N] " reply
  [[ "${reply,,}" == "y" ]] || { echo "aborted"; exit 1; }
fi

ROOT_PASS="${MYSQL_ROOT_PASS:-}"
if [[ -z "$ROOT_PASS" && -f "$CRED_FILE" ]]; then
  ROOT_PASS="$(awk -F': *' '/^\[MySQL root\]/{f=1; next} /^\[/{f=0} f && /^password/{print $2; exit}' "$CRED_FILE")"
fi

if [[ -n "$ROOT_PASS" ]]; then
  MYSQL_AUTH=(-u root -p"$ROOT_PASS")
else
  echo "MySQL root password prompt:"
  MYSQL_AUTH=(-u root -p)
fi

echo "Rotating MySQL password..."
mysql "${MYSQL_AUTH[@]}" <<SQL
ALTER USER '${DJANGO_DB_USER}'@'localhost' IDENTIFIED BY '${NEW_DB_PASS}';
FLUSH PRIVILEGES;
SQL

umask 077
sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=${NEW_SECRET}|" "$ENV_FILE"
sed -i "s|^DJANGO_DB_PASSWORD=.*|DJANGO_DB_PASSWORD=${NEW_DB_PASS}|" "$ENV_FILE"
chmod 640 "$ENV_FILE"
chown root:www-data "$ENV_FILE" 2>/dev/null || true

if [[ -f "$SQLCONF" ]]; then
  sed -i "s/^\(\s*\)password\s*=.*/\1password = \"${NEW_DB_PASS}\"/" "$SQLCONF"
  echo "  ✔ FreeRADIUS sql module updated"
else
  echo "  ⚠ $SQLCONF not found — update FreeRADIUS manually"
fi

if [[ -f "$CRED_FILE" ]]; then
  sed -i "s|^db pass   :.*|db pass   : ${NEW_DB_PASS}|" "$CRED_FILE"
  python3 - "$CRED_FILE" "$NEW_SECRET" <<'PY'
import sys
path, secret = sys.argv[1], sys.argv[2]
lines = open(path).read().splitlines()
out, replace_next, changed = [], False, False
for line in lines:
    if replace_next:
        out.append(secret)
        replace_next = False
        changed = True
        continue
    out.append(line)
    if line.strip() == '[Django SECRET_KEY]':
        replace_next = True
if not changed:
    out.extend(['', '[Django SECRET_KEY]', secret])
open(path, 'w').write('\n'.join(out) + '\n')
PY
  chmod 600 "$CRED_FILE"
  echo "  ✔ credentials file updated"
fi

systemctl restart gunicorn
systemctl restart freeradius
sleep 2

if curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1; then
  echo "  ✔ /healthz OK"
else
  echo "  ⚠ /healthz check failed — inspect: journalctl -u gunicorn -n 50"
fi

echo "Rotation complete. Now purge the leaked values from git history"
echo "(see docs/SECURITY.md) and force-push only after rotating."
