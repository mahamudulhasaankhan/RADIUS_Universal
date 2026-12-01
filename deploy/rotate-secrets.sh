#!/usr/bin/env bash
# Rotate PostgreSQL app password + FastAPI admin credentials.
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo 'must run as root' >&2; exit 1; }
ENV_FILE="${ENV_FILE:-/opt/radius_manager/.env}"
CRED_FILE="${CRED_FILE:-/root/deployment_credentials.txt}"
[[ -r "$ENV_FILE" ]] || { echo "missing $ENV_FILE" >&2; exit 1; }
[[ -x /usr/local/sbin/radius-manager-backup ]] && /usr/local/sbin/radius-manager-backup
set -a; . "$ENV_FILE"; set +a
read -r DB_USER DB_NAME < <(python3 - <<'PY'
import os
from urllib.parse import urlparse, unquote
u=urlparse(os.environ['DATABASE_URL'])
print(unquote(u.username or ''), (u.path or '').lstrip('/'))
PY
)
[[ "$DB_USER" =~ ^[A-Za-z_][A-Za-z0-9_]*$ && "$DB_NAME" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo 'invalid database identifier' >&2; exit 1; }
NEW_DB_PASS="$(openssl rand -hex 32)"
NEW_ADMIN_PASS="$(openssl rand -hex 32)"
NEW_ADMIN_SECRET="$(openssl rand -hex 48)"

runuser -u postgres -- psql -v ON_ERROR_STOP=1 <<SQL
ALTER ROLE ${DB_USER} WITH PASSWORD '${NEW_DB_PASS}';
SQL

export ENV_FILE NEW_DB_PASS NEW_ADMIN_PASS NEW_ADMIN_SECRET
python3 - <<'PY'
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, quote
import os
p=Path(os.environ['ENV_FILE'])
lines=p.read_text().splitlines()
old=next((x.split('=',1)[1] for x in lines if x.startswith('DATABASE_URL=')), '')
u=urlsplit(old)
netloc=f"{quote(u.username or '', safe='')}:{quote(os.environ['NEW_DB_PASS'], safe='')}@{u.hostname}"
if u.port: netloc += f":{u.port}"
values={'DATABASE_URL':urlunsplit((u.scheme,netloc,u.path,u.query,u.fragment)), 'ADMIN_USER':'admin', 'ADMIN_PASS':os.environ['NEW_ADMIN_PASS'], 'ADMIN_SECRET':os.environ['NEW_ADMIN_SECRET']}
seen=set(); out=[]
for line in lines:
    key=line.split('=',1)[0] if '=' in line else None
    if key in values: out.append(f'{key}={values[key]}'); seen.add(key)
    else: out.append(line)
for key,value in values.items():
    if key not in seen: out.append(f'{key}={value}')
p.write_text('\n'.join(out)+'\n')
os.chmod(p,0o640); os.chown(p,0,33)
PY

FR_CONF_DIR="$(find /etc/freeradius -mindepth 1 -maxdepth 1 -type d -regex '.*/[0-9]+\.[0-9]+' | sort -V | tail -n1)"
export SQLCONF="$FR_CONF_DIR/mods-available/sql"
python3 - <<'PY'
from pathlib import Path
import os, re
p=Path(os.environ['SQLCONF'])
s=p.read_text()
s,n=re.subn(r'(?m)^\s*password\s*=.*$', lambda _: chr(9)+'password = "'+os.environ['NEW_DB_PASS']+'"', s, count=1)
if n != 1: raise SystemExit('could not locate active FreeRADIUS SQL password setting')
p.write_text(s)
PY
export CRED_FILE DB_NAME DB_USER
python3 - <<'PY'
from pathlib import Path
import os
p=Path(os.environ['CRED_FILE'])
p.write_text(f"[PostgreSQL application DB]\ndatabase: {os.environ['DB_NAME']}\nuser: {os.environ['DB_USER']}\npassword: {os.environ['NEW_DB_PASS']}\n\n[FastAPI Admin]\nusername: admin\npassword: {os.environ['NEW_ADMIN_PASS']}\n")
os.chmod(p,0o600)
PY
systemctl restart radius-manager.service freeradius
curl -kfsS https://127.0.0.1/healthz >/dev/null
echo 'Rotated PostgreSQL app and FastAPI admin credentials; new values are in /root/deployment_credentials.txt.'
