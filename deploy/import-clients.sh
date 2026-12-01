#!/usr/bin/env bash
# Import non-local single-IP clients.conf entries into PostgreSQL `nas`.
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo 'must run as root' >&2; exit 1; }
ENV_FILE="${ENV_FILE:-/opt/radius_manager/.env}"
FR_CONF_DIR="${FR_CONF_DIR:-$(find /etc/freeradius -mindepth 1 -maxdepth 1 -type d -regex '.*/[0-9]+\.[0-9]+' | sort -V | tail -n1)}"
CLIENTS_CONF="${CLIENTS_CONF:-$FR_CONF_DIR/clients.conf}"
[[ -r "$CLIENTS_CONF" ]] || { echo "No $CLIENTS_CONF; nothing to import."; exit 0; }
[[ -r "$ENV_FILE" ]] || { echo "Missing $ENV_FILE" >&2; exit 1; }
set -a; . "$ENV_FILE"; set +a
export CLIENTS_CONF
/opt/radius_manager/.venv/bin/python - <<'PY'
import os, re
import psycopg

text = open(os.environ['CLIENTS_CONF'], errors='ignore').read()
blocks = re.findall(r'^client\s+(\S+)\s*\{(.*?)^\}', text, re.S | re.M)
rows, skipped = [], []
for name, body in blocks:
    m_ip = re.search(r'^\s*(?:ipaddr|ipv4addr)\s*=\s*(\S+)', body, re.M)
    m_secret = re.search(r'^\s*secret\s*=\s*(\S+)', body, re.M)
    if not m_ip or not m_secret:
        continue
    ip, secret = m_ip.group(1).strip('"'), m_secret.group(1).strip('"')
    if name.startswith('localhost') or ip in ('127.0.0.1', '::1'):
        continue
    if '/' in ip or ip == '*':
        skipped.append(name)
        continue
    rows.append((ip, name[:32], secret))

with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    with conn.cursor() as cur:
        imported = 0
        for ip, name, secret in rows:
            cur.execute(
                "INSERT INTO nas (nasname, shortname, type, secret, description) "
                "SELECT %s, %s, 'other', %s, 'imported from clients.conf' "
                "WHERE NOT EXISTS (SELECT 1 FROM nas WHERE nasname=%s)",
                (ip, name, secret, ip),
            )
            imported += cur.rowcount
print(f'clients={len(rows)} imported={imported} skipped_ranges={len(skipped)}')
if skipped:
    print('CIDR/range clients require individual PostgreSQL nas rows:', ', '.join(skipped))
PY