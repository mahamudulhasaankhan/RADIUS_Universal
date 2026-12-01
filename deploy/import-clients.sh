#!/bin/bash
# Import existing FreeRADIUS clients.conf NAS entries into the `nas` SQL table
# before deploy.sh switches the server to `read_clients = yes`.
#
#   sudo bash deploy/import-clients.sh
#
# Safe to re-run: existing (nasname) rows are not duplicated. CIDR/range
# clients are skipped with a warning (SQL read_clients expects single IPs).
set -euo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }

FR_CONF_DIR="${FR_CONF_DIR:-$(ls -d /etc/freeradius/[0-9]* 2>/dev/null | sort -V | tail -n1)}"
CLIENTS_CONF="${CLIENTS_CONF:-$FR_CONF_DIR/clients.conf}"
SETTINGS_FILE="${SETTINGS_FILE:-/opt/radius_manager/radius_manager/settings.py}"

[[ -f "$CLIENTS_CONF" ]] || { echo "no $CLIENTS_CONF — nothing to import"; exit 0; }
[[ -f "$SETTINGS_FILE" ]] || {
  echo "no live settings at $SETTINGS_FILE — add NAS devices in Django admin instead"
  exit 0
}

CLIENTS_CONF="$CLIENTS_CONF" SETTINGS_FILE="$SETTINGS_FILE" python3 - <<'PY'
import os, re, subprocess, sys

clients_conf = os.environ['CLIENTS_CONF']
settings_file = os.environ['SETTINGS_FILE']

text = open(clients_conf, errors='ignore').read()
settings = open(settings_file, errors='ignore').read()

db_match = re.search(r"DATABASES\s*=\s*\{(.*?)\n\}", settings, re.S)
if not db_match:
    print('cannot parse DATABASES from settings — skipping import')
    sys.exit(0)
block = db_match.group(1)

def grab(key, default=''):
    m = re.search(r"'%s'\s*:\s*'([^']*)'" % key, block)
    return m.group(1) if m else default

db, user, pw = grab('NAME'), grab('USER'), grab('PASSWORD')
if not db or not user:
    print('database credentials not found — skipping import')
    sys.exit(0)

blocks = re.findall(r'^client\s+(\S+)\s*\{(.*?)^\}', text, re.S | re.M)
rows, skipped = [], []
for name, body in blocks:
    ip_match = re.search(r'^\s*ipaddr\s*=\s*(\S+)', body, re.M)
    if not ip_match:
        ip_match = re.search(r'^\s*ipv4addr\s*=\s*(\S+)', body, re.M)
    secret_match = re.search(r'^\s*secret\s*=\s*(\S+)', body, re.M)
    if not ip_match or not secret_match:
        continue
    ip = ip_match.group(1).strip('"')
    secret = secret_match.group(1).strip('"')
    if name.startswith('localhost') or ip in ('127.0.0.1', '::1'):
        continue
    if '/' in ip:
        skipped.append(name)
        continue
    rows.append((ip, name, secret))

def sql_escape(value):
    return value.replace('\\', '\\\\').replace("'", "''")

statements = []
for ip, name, secret in rows:
    statements.append(
        "INSERT INTO nas (nasname, shortname, type, secret, server, community, description) "
        "SELECT '{ip}','{name}','other','{secret}','','','imported from clients.conf' "
        "WHERE NOT EXISTS (SELECT 1 FROM nas WHERE nasname='{ip}');".format(
            ip=sql_escape(ip), name=sql_escape(name[:32]), secret=sql_escape(secret)
        )
    )

if not statements:
    print(f'clients_found=0 (skipped_ranges={len(skipped)}) — nothing to import')
    sys.exit(0)

env = dict(os.environ, MYSQL_PWD=pw)
result = subprocess.run(
    ['mysql', '-u', user, '-h', 'localhost', db],
    input='\n'.join(statements), text=True, env=env,
    capture_output=True,
)
if result.returncode != 0:
    print('import failed:', result.stderr.strip()[:200])
    sys.exit(1)
print(f'clients_found={len(rows)} imported_or_already_present={len(rows)} skipped_ranges={len(skipped)}')
if skipped:
    print('WARNING: CIDR clients need to be split into single-IP nas rows:', ', '.join(skipped))
PY
