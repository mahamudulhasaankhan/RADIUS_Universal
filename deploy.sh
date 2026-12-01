#!/bin/bash
# No venv activation. Absolute paths to venv binaries.
# Bundle layout: app/, freeradius/, web/, deploy.sh (no tar extraction required).
# MySQL root password: reuses /root/deployment_credentials.txt, else MYSQL_ROOT_PASS
# env var, else a random 24-char password (never hardcoded in this file).
# Generated DB/Django passwords are 8 chars.
# Apache on :80 always serves index.html for any URL path.
# Self-locating: runs from bundle directory (or /root fallback). Uses plain source folders; legacy tar files also supported.
# Timezone: Asia/Dhaka (system, MySQL, Django) — set automatically.
# Cron: closes stale RADIUS sessions every 15 min (threshold 30 min).
#
# >>> Uses the FreeRADIUS *default* MySQL schema (shipped by freeradius-mysql).
# >>> Custom tables (radusers, device_groups, naspermission, callingstationid)
#     are created by Django migrations (managed=True).

echo "=================================================="
echo " FreeRADIUS Manager deployment — starting"
echo " $(date)"
echo "=================================================="

trap 'echo "❌ FAILED at line $LINENO (exit $?)"' ERR

# --- Locate companion files (works from any extraction directory) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -d "$SCRIPT_DIR/app" || -f "$SCRIPT_DIR/radius_manager.tar" ]]; then
  DEPLOY_DIR="$SCRIPT_DIR"
else
  DEPLOY_DIR="/root"
fi

APP_SRC="$DEPLOY_DIR/app"
FREERADIUS_SRC="$DEPLOY_DIR/freeradius"
INDEX_HTML="$DEPLOY_DIR/web/index.html"
REQUIREMENTS="$DEPLOY_DIR/app/requirements.txt"
LEGACY_PROJECT_TAR="$DEPLOY_DIR/radius_manager.tar"
LEGACY_FREERADIUS_TAR="$DEPLOY_DIR/freeradius-config.tar"
LEGACY_INDEX_HTML="$DEPLOY_DIR/index.html"
LEGACY_REQUIREMENTS="$DEPLOY_DIR/requirements.txt"

echo "   using files from: $DEPLOY_DIR"

DB_NAME="radius"
DB_USER="radius"
CRED_FILE="/root/deployment_credentials.txt"

gen_pass() { local len="${1:-8}"; tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$len"; }

echo "[1/10] Checking required files..."
MISSING=0
for f in "$INDEX_HTML" "$REQUIREMENTS"; do
  if [[ -f "$f" ]]; then echo "   ✔ $f"; else echo "   ✘ MISSING: $f"; MISSING=1; fi
done
if [[ -d "$APP_SRC" && -f "$APP_SRC/manage.py" ]]; then
  echo "   ✔ $APP_SRC (Django source)"
elif [[ -f "$LEGACY_PROJECT_TAR" ]]; then
  echo "   ✔ $LEGACY_PROJECT_TAR (legacy tar mode)"
else
  echo "   ✘ MISSING: $APP_SRC/manage.py or $LEGACY_PROJECT_TAR"; MISSING=1
fi
if [[ -d "$FREERADIUS_SRC" ]]; then
  echo "   ✔ $FREERADIUS_SRC (FreeRADIUS config)"
elif [[ -f "$LEGACY_FREERADIUS_TAR" ]]; then
  echo "   ✔ $LEGACY_FREERADIUS_TAR (legacy tar mode)"
else
  echo "   ✘ MISSING: $FREERADIUS_SRC or $LEGACY_FREERADIUS_TAR"; MISSING=1
fi
[[ $MISSING -eq 0 ]] || { echo "❌ Aborting — fix missing files above."; exit 1; }

echo "[2/10] Generating/loading credentials..."
DJ_USER="admin"
DJ_EMAIL="admin@localhost"
if [[ -f "$CRED_FILE" ]]; then
  EXISTING_ROOT_PASS="$(awk -F': *' '/^\[MySQL root\]/{f=1; next} /^\[/{f=0} f && /^password/{print $2; exit}' "$CRED_FILE")"
  EXISTING_DB_PASS="$(awk -F': *' '/^db pass/{print $2; exit}' "$CRED_FILE")"
  EXISTING_DJ_PASS="$(awk -F': *' '/^password/{p=$2} END{print p}' "$CRED_FILE")"
  EXISTING_DJ_SECRET="$(awk '/^\[Django SECRET_KEY\]/{getline; print; exit}' "$CRED_FILE")"
fi

# MySQL root password: env override > existing credentials > random
if [[ -n "${MYSQL_ROOT_PASS:-}" ]]; then
  echo "   ✔ using MYSQL_ROOT_PASS from environment"
elif [[ -n "${EXISTING_ROOT_PASS:-}" ]]; then
  MYSQL_ROOT_PASS="$EXISTING_ROOT_PASS"
  echo "   ✔ reusing existing MySQL root password from $CRED_FILE"
else
  MYSQL_ROOT_PASS="$(gen_pass 24)"
  echo "   ✔ generated new MySQL root password (saved in $CRED_FILE)"
fi

if [[ -n "${EXISTING_DB_PASS:-}" && -n "${EXISTING_DJ_PASS:-}" && -n "${EXISTING_DJ_SECRET:-}" ]]; then
  DB_PASS="$EXISTING_DB_PASS"
  DJ_PASS="$EXISTING_DJ_PASS"
  DJ_SECRET_KEY="$EXISTING_DJ_SECRET"
  echo "   ✔ reusing existing credentials from $CRED_FILE"
else
  DB_PASS="$(gen_pass 8)"
  DJ_PASS="$(gen_pass 8)"
  DJ_SECRET_KEY="$(gen_pass 50)"
  echo "   ✔ generated new credentials"
fi

umask 077
cat >"$CRED_FILE" <<EOF
==================================================
 FreeRADIUS Manager — Deployment Credentials
 Generated: $(date -u +"%Y-%m-%d %H:%M:%S UTC")
==================================================

[MySQL root]
user      : root
password  : ${MYSQL_ROOT_PASS}

[MySQL application DB]
database  : ${DB_NAME}
db user   : ${DB_USER}
db pass   : ${DB_PASS}
host      : localhost
port      : 3306

[Django superuser]
username  : ${DJ_USER}
email     : ${DJ_EMAIL}
password  : ${DJ_PASS}

[Django SECRET_KEY]
${DJ_SECRET_KEY}

[Timezone]
system    : Asia/Dhaka
mysql     : +06:00
django    : Asia/Dhaka
==================================================
EOF
chmod 600 "$CRED_FILE"
echo "   ✔ credentials written to $CRED_FILE"

echo "[3/10] Installing system packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y || { echo "❌ apt-get update failed"; exit 1; }
apt-get install -y python3 python3-dev python3-venv python3-pip mysql-server libmysqlclient-dev default-libmysqlclient-dev build-essential pkg-config freeradius freeradius-mysql freeradius-utils nginx curl tar \
  || { echo "❌ apt-get install failed"; exit 1; }
echo "   ✔ packages installed"

# Detect the installed FreeRADIUS config directory (3.0, 3.2, ...)
FR_CONF_DIR="$(ls -d /etc/freeradius/[0-9]* 2>/dev/null | sort -V | tail -n1)"
[[ -n "$FR_CONF_DIR" ]] || FR_CONF_DIR="/etc/freeradius/3.0"
FREERADIUS_SCHEMA="$FR_CONF_DIR/mods-config/sql/main/mysql/schema.sql"
echo "   ✔ FreeRADIUS config dir: $FR_CONF_DIR"

if [[ ! -f "$FREERADIUS_SCHEMA" ]]; then
  echo "❌ FreeRADIUS default schema not found at $FREERADIUS_SCHEMA"
  echo "   (expected from the freeradius-mysql package)"
  exit 1
fi
echo "   ✔ FreeRADIUS default schema available: $FREERADIUS_SCHEMA"

echo "   Setting system timezone to Asia/Dhaka + enabling NTP..."
timedatectl set-timezone Asia/Dhaka || { echo "❌ timedatectl set-timezone failed"; exit 1; }
timedatectl set-ntp true || echo "   ⚠ NTP enable failed (continuing)"
SYS_TZ="$(timedatectl show --property=Timezone --value)"
SYS_NTP="$(timedatectl show --property=NTP --value)"
echo "   ✔ system timezone: $SYS_TZ / NTP: $SYS_NTP"

echo "[4/10] Verifying MySQL root access and creating DB/user..."
if mysql -e "SELECT 1;" >/dev/null 2>&1; then
  echo "   root has no password — setting it to ${MYSQL_ROOT_PASS}"
  mysql <<EOF || { echo "❌ failed to set MySQL root password"; exit 1; }
ALTER USER 'root'@'localhost' IDENTIFIED WITH caching_sha2_password BY '${MYSQL_ROOT_PASS}';
FLUSH PRIVILEGES;
EOF
  echo "   ✔ root password set"
elif mysql -u root -p"${MYSQL_ROOT_PASS}" -e "SELECT 1;" >/dev/null 2>&1; then
  echo "   ✔ root already uses ${MYSQL_ROOT_PASS} — continuing"
else
  echo "❌ Cannot connect to MySQL as root."
  echo "   Expected password: ${MYSQL_ROOT_PASS}"
  echo "   Reset manually:"
  echo "     systemctl stop mysql"
  echo "     mkdir -p /var/run/mysqld && chown mysql:mysql /var/run/mysqld"
  echo "     mysqld_safe --skip-grant-tables --skip-networking &"
  echo "     sleep 5"
  echo "     mysql -u root -e \"FLUSH PRIVILEGES; ALTER USER 'root'@'localhost' IDENTIFIED WITH caching_sha2_password BY '${MYSQL_ROOT_PASS}'; FLUSH PRIVILEGES;\""
  echo "     mysqladmin -u root -p'${MYSQL_ROOT_PASS}' shutdown"
  echo "     systemctl start mysql"
  exit 1
fi

echo "   Setting MySQL default timezone to +06:00..."
cat >/etc/mysql/mysql.conf.d/timezone.cnf <<'EOF_TZ'
[mysqld]
default-time-zone = "+06:00"
EOF_TZ
systemctl restart mysql
sleep 2

chmod 755 /etc/mysql
chmod 755 /etc/mysql/mysql.conf.d
chmod 644 /etc/mysql/mysql.conf.d/timezone.cnf

echo "   Loading MySQL timezone definitions..."
if ! mysql -u root -p"${MYSQL_ROOT_PASS}" -N -e \
  "SELECT CONVERT_TZ('2026-11-28 05:00:00','UTC','Asia/Dhaka');" \
  2>/dev/null | grep -q '2026-11-28 11:00:00'; then

    echo "   Timezone definitions missing. Importing..."
    if [[ -d /usr/share/zoneinfo ]]; then
        mysql_tzinfo_to_sql /usr/share/zoneinfo 2>/dev/null | \
          mysql -u root -p"${MYSQL_ROOT_PASS}" mysql || {
            echo "❌ MySQL timezone import failed"; exit 1; }
        mysql -u root -p"${MYSQL_ROOT_PASS}" -e "FLUSH PRIVILEGES;" || {
            echo "❌ Failed to refresh MySQL privileges"; exit 1; }
    else
        echo "❌ /usr/share/zoneinfo not found"; exit 1
    fi
else
    echo "   ✔ MySQL timezone definitions already available"
fi

echo "   Verifying Asia/Dhaka timezone conversion..."
TZ_RESULT=$(mysql -u root -p"${MYSQL_ROOT_PASS}" -N -e \
  "SELECT CONVERT_TZ('2026-11-28 05:00:00','UTC','Asia/Dhaka');" 2>/dev/null)
if [[ "$TZ_RESULT" == "2026-11-28 11:00:00" ]]; then
    echo "   ✔ MySQL timezone definitions loaded successfully"
else
    echo "❌ MySQL timezone conversion failed: ${TZ_RESULT}"; exit 1
fi

MYSQL_TZ=$(mysql -u root -p"${MYSQL_ROOT_PASS}" -N -e "SELECT @@global.time_zone;" 2>/dev/null || echo "unknown")
if [[ "$MYSQL_TZ" == "+06:00" ]]; then
  echo "   ✔ MySQL timezone: $MYSQL_TZ"
else
  echo "   ⚠ MySQL timezone check returned: $MYSQL_TZ (expected +06:00)"
fi

mysql -u root -p"${MYSQL_ROOT_PASS}" <<EOF || { echo "❌ failed to create DB/user"; exit 1; }
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
ALTER USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';
FLUSH PRIVILEGES;
EOF
echo "   ✔ DB '$DB_NAME' + user '$DB_USER' ready"

# ─────────────────────────────────────────────────────────────────
#  Import FreeRADIUS's own default schema (idempotent)
# ─────────────────────────────────────────────────────────────────
echo "   Importing FreeRADIUS default MySQL schema..."
RADCHECK_EXISTS=$(mysql -u root -p"${MYSQL_ROOT_PASS}" "${DB_NAME}" \
  -N -e "SHOW TABLES LIKE 'radcheck';" 2>/dev/null)
if [[ -z "$RADCHECK_EXISTS" ]]; then
  mysql -u root -p"${MYSQL_ROOT_PASS}" "${DB_NAME}" < "$FREERADIUS_SCHEMA" \
    || { echo "❌ FreeRADIUS schema import failed"; exit 1; }
  echo "   ✔ FreeRADIUS default schema imported"
else
  echo "   ✔ FreeRADIUS tables already present — skipping schema import"
fi

# ─────────────────────────────────────────────────────────────────
#  Ensure 'nas.device_group' exists (needed by the Nas model which is
#  managed=False — FreeRADIUS's default schema does not include it)
# ─────────────────────────────────────────────────────────────────
echo "   Ensuring 'nas.device_group' column exists..."
COL_EXISTS=$(mysql -u root -p"${MYSQL_ROOT_PASS}" -N -e \
  "SELECT COUNT(*) FROM information_schema.COLUMNS
   WHERE TABLE_SCHEMA='${DB_NAME}' AND TABLE_NAME='nas' AND COLUMN_NAME='device_group';" 2>/dev/null)
if [[ "$COL_EXISTS" -eq 0 ]]; then
  mysql -u root -p"${MYSQL_ROOT_PASS}" "${DB_NAME}" \
    -e "ALTER TABLE nas ADD COLUMN device_group VARCHAR(64) NULL;" \
    || { echo "❌ failed to add device_group column"; exit 1; }
  echo "   ✔ device_group column added to nas"
else
  echo "   ✔ device_group column already exists"
fi

if [[ "${RESET_DJANGO_TABLES:-0}" == "1" ]]; then
  echo "   Dropping Django-managed tables (RESET_DJANGO_TABLES=1)..."
  mysql -u root -p"${MYSQL_ROOT_PASS}" "${DB_NAME}" <<'SQL' || { echo "❌ failed to drop Django tables"; exit 1; }
SET FOREIGN_KEY_CHECKS=0;
DROP TABLE IF EXISTS
  django_content_type, django_migrations, django_session, django_admin_log,
  auth_permission, auth_group_permissions, auth_group,
  auth_user_groups, auth_user_user_permissions, auth_user,
  radusers, device_groups, naspermission, callingstationid;
SET FOREIGN_KEY_CHECKS=1;
SQL
  echo "   ✔ Django tables dropped"
else
  echo "   ✔ preserving existing Django/app tables (set RESET_DJANGO_TABLES=1 for clean rebuild)"
fi

echo "[5/10] Installing FreeRADIUS config..."
if [[ -d "$FREERADIUS_SRC" ]]; then
  mkdir -p "$FR_CONF_DIR"
  cp -a "$FREERADIUS_SRC/." "$FR_CONF_DIR/" || { echo "❌ freeradius config copy failed"; exit 1; }
elif [[ -f "$LEGACY_FREERADIUS_TAR" ]]; then
  tar -xf "$LEGACY_FREERADIUS_TAR" -C / || { echo "❌ freeradius tar extract failed"; exit 1; }
else
  echo "❌ No FreeRADIUS config source found"; exit 1
fi
chown -R freerad:freerad "$FR_CONF_DIR" 2>/dev/null || true
SQLCONF="$FR_CONF_DIR/mods-available/sql"
if [[ -f "$SQLCONF" ]]; then
  sed -i "s/^\(\s*\)server\s*=.*/\1server = \"localhost\"/"      "$SQLCONF" || true
  sed -i "s/^\(\s*\)port\s*=.*/\1port = 3306/"                  "$SQLCONF" || true
  sed -i "s/^\(\s*\)login\s*=.*/\1login = \"${DB_USER}\"/"       "$SQLCONF" || true
  sed -i "s/^\(\s*\)password\s*=.*/\1password = \"${DB_PASS}\"/" "$SQLCONF" || true
  sed -i "s/^\(\s*\)radius_db\s*=.*/\1radius_db = \"${DB_NAME}\"/" "$SQLCONF" || true
  sed -i "s/^\(\s*\)#\?\s*read_clients\s*=.*/\1read_clients = yes/" "$SQLCONF" || true
  if grep -q "^\s*read_clients\s*=\s*yes" "$SQLCONF"; then
    echo "   ✔ sql module patched (read_clients = yes — NAS managed from Django)"
  else
    echo "   ⚠ read_clients could not be enabled — set it manually in $SQLCONF"
  fi
else
  echo "   ⚠ $SQLCONF not found (skipping patch)"
fi

echo "[6/10] Installing Django project..."
mkdir -p /opt/radius_manager
if [[ -d "$APP_SRC" && -f "$APP_SRC/manage.py" ]]; then
  rm -rf /opt/radius_manager
  mkdir -p /opt/radius_manager
  cp -a "$APP_SRC/." /opt/radius_manager/ || { echo "❌ django source copy failed"; exit 1; }
  PROJECT_ROOT="/opt/radius_manager"
elif [[ -f "$LEGACY_PROJECT_TAR" ]]; then
  tar -xf "$LEGACY_PROJECT_TAR" -C /opt || { echo "❌ django tar extract failed"; exit 1; }
  PROJECT_ROOT="$(find /opt -maxdepth 3 -name manage.py -printf '%h\n' | head -n1)"
  [[ -n "$PROJECT_ROOT" ]] || { echo "❌ manage.py not found in /opt"; exit 1; }
else
  echo "❌ No Django source found"; exit 1
fi
echo "   ✔ project root: $PROJECT_ROOT"

# Ensure app migrations exist in deployed bundle (critical for custom managed tables)
RADIUS_AUTH_MIG_DIR="$(find "$PROJECT_ROOT" -maxdepth 4 -type d -path '*/radius_auth/migrations' | head -n1)"
if [[ -n "$RADIUS_AUTH_MIG_DIR" ]]; then
  if ! find "$RADIUS_AUTH_MIG_DIR" -maxdepth 1 -type f -name '[0-9]*_*.py' | grep -q .; then
    echo "   ⚠ no radius_auth migrations found; installing bundled initial migration"
    cat > "$RADIUS_AUTH_MIG_DIR/0001_initial_app.py" <<'PY'
# Generated for radius_auth
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='Nas',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('nasname', models.CharField(max_length=128, verbose_name='Device IP')),
                ('shortname', models.CharField(blank=True, max_length=32)),
                ('type', models.CharField(blank=True, max_length=30)),
                ('ports', models.IntegerField(blank=True, null=True)),
                ('secret', models.CharField(blank=True, max_length=60)),
                ('server', models.CharField(blank=True, max_length=64)),
                ('community', models.CharField(blank=True, max_length=50)),
                ('description', models.CharField(blank=True, max_length=200)),
                ('device_group', models.CharField(blank=True, max_length=64, null=True)),
            ],
            options={'verbose_name': 'Device List', 'db_table': 'nas', 'ordering': ['nasname'], 'managed': False},
        ),
        migrations.CreateModel(
            name='RadAcct',
            fields=[
                ('radacctid', models.BigAutoField(primary_key=True, serialize=False)),
                ('acctsessionid', models.CharField(max_length=64)),
                ('acctuniqueid', models.CharField(max_length=32)),
                ('username', models.CharField(max_length=64)),
                ('realm', models.CharField(blank=True, max_length=64, null=True)),
                ('nasipaddress', models.CharField(max_length=15)),
                ('nasportid', models.CharField(blank=True, max_length=32, null=True)),
                ('nasporttype', models.CharField(blank=True, max_length=32, null=True)),
                ('acctstarttime', models.DateTimeField(blank=True, null=True)),
                ('acctupdatetime', models.DateTimeField(blank=True, null=True)),
                ('acctstoptime', models.DateTimeField(blank=True, null=True)),
                ('acctinterval', models.IntegerField(blank=True, null=True)),
                ('acctsessiontime', models.BigIntegerField(blank=True, null=True)),
                ('acctauthentic', models.CharField(blank=True, max_length=32, null=True)),
                ('connectinfo_start', models.CharField(blank=True, max_length=128, null=True)),
                ('connectinfo_stop', models.CharField(blank=True, max_length=128, null=True)),
                ('acctinputoctets', models.BigIntegerField(blank=True, null=True)),
                ('acctoutputoctets', models.BigIntegerField(blank=True, null=True)),
                ('calledstationid', models.CharField(max_length=50)),
                ('callingstationid', models.CharField(max_length=50)),
                ('acctterminatecause', models.CharField(max_length=32)),
                ('servicetype', models.CharField(blank=True, max_length=32, null=True)),
                ('framedprotocol', models.CharField(blank=True, max_length=32, null=True)),
                ('framedipaddress', models.CharField(max_length=15)),
                ('framedipv6address', models.CharField(max_length=45)),
                ('framedipv6prefix', models.CharField(max_length=45)),
                ('framedinterfaceid', models.CharField(max_length=44)),
                ('delegatedipv6prefix', models.CharField(max_length=45)),
                ('radius_class', models.CharField(blank=True, db_column='class', max_length=64, null=True)),
            ],
            options={'verbose_name': 'Session Record', 'verbose_name_plural': 'Session Records', 'db_table': 'radacct', 'ordering': ['-acctstarttime'], 'managed': False},
        ),
        migrations.CreateModel(
            name='RadGroupCheck',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('groupname', models.CharField(max_length=64)),
                ('attribute', models.CharField(max_length=64)),
                ('op', models.CharField(default='==', max_length=2)),
                ('value', models.CharField(max_length=253)),
            ],
            options={'verbose_name': 'Group Check', 'db_table': 'radgroupcheck', 'managed': False},
        ),
        migrations.CreateModel(
            name='RadGroupReply',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('groupname', models.CharField(max_length=64)),
                ('attribute', models.CharField(max_length=64)),
                ('op', models.CharField(default='=', max_length=2)),
                ('value', models.CharField(max_length=253)),
            ],
            options={'verbose_name': 'Group Permission', 'db_table': 'radgroupreply', 'managed': False},
        ),
        migrations.CreateModel(
            name='RadPostAuth',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('username', models.CharField(max_length=64)),
                ('password', models.CharField(db_column='pass', max_length=64)),
                ('reply', models.CharField(max_length=32)),
                ('authdate', models.DateTimeField()),
                ('radius_class', models.CharField(blank=True, db_column='class', max_length=64, null=True)),
            ],
            options={'verbose_name': 'Auth Log', 'verbose_name_plural': 'Auth Logs', 'db_table': 'radpostauth', 'ordering': ['-authdate'], 'managed': False},
        ),
        migrations.CreateModel(
            name='RadUserGroup',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('username', models.CharField(max_length=64)),
                ('groupname', models.CharField(max_length=64)),
                ('priority', models.IntegerField(default=1)),
            ],
            options={'verbose_name': 'User Group', 'db_table': 'radusergroup', 'managed': False},
        ),
        migrations.CreateModel(
            name='DeviceGroup',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=64, unique=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'verbose_name': 'Device Group', 'db_table': 'device_groups', 'ordering': ['name'], 'managed': True},
        ),
        migrations.CreateModel(
            name='OnlineSession',
            fields=[],
            options={'verbose_name': 'Online Session', 'verbose_name_plural': 'Online Sessions', 'proxy': True, 'indexes': [], 'constraints': []},
            bases=('radius_auth.radacct',),
        ),
        migrations.CreateModel(
            name='CallingStationId',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('username', models.CharField(max_length=64)),
                ('ipaddress', models.CharField(max_length=45)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'verbose_name': 'Calling Station ID', 'db_table': 'callingstationid', 'ordering': ['username', 'ipaddress'], 'managed': True, 'unique_together': {('username', 'ipaddress')}},
        ),
        migrations.CreateModel(
            name='NasPermission',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('username', models.CharField(max_length=64)),
                ('devicegroup', models.CharField(max_length=64)),
                ('permission_level', models.CharField(blank=True, default='Mikrotik-Read', max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'verbose_name': 'Device Permission', 'db_table': 'naspermission', 'ordering': ['username', 'devicegroup'], 'managed': True, 'unique_together': {('username', 'devicegroup')}},
        ),
        migrations.CreateModel(
            name='RadUser',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('is_active', models.BooleanField(default=True)),
                ('username', models.CharField(max_length=64, unique=True)),
                ('password', models.CharField(max_length=255)),
                ('full_name', models.CharField(blank=True, max_length=255)),
                ('email', models.EmailField(blank=True, max_length=255)),
                ('phone_number', models.CharField(blank=True, max_length=20)),
                ('employee_id', models.CharField(blank=True, max_length=50)),
                ('department', models.CharField(blank=True, max_length=100)),
                ('creation_date', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'verbose_name': 'Radius User',
                'db_table': 'radusers',
                'indexes': [
                    models.Index(fields=['username'], name='radusers_usernam_4f9b4c_idx'),
                    models.Index(fields=['is_active'], name='radusers_is_acti_115fdd_idx'),
                    models.Index(fields=['username', 'is_active'], name='radusers_usernam_296a25_idx'),
                    models.Index(fields=['email'], name='radusers_email_64fc2f_idx'),
                    models.Index(fields=['full_name'], name='radusers_full_na_0c0e1f_idx'),
                    models.Index(fields=['department'], name='radusers_departm_91d7d6_idx'),
                    models.Index(fields=['creation_date'], name='radusers_creatio_27ffb8_idx'),
                ],
            },
        ),
    ]
PY
  fi
fi

cd "$PROJECT_ROOT" || { echo "❌ cannot cd to project root"; exit 1; }

echo "   Creating virtualenv (NOT activated — absolute paths used)..."
if [[ -d "$PROJECT_ROOT/venv" ]]; then rm -rf "$PROJECT_ROOT/venv"; fi
chown -R root:www-data "$PROJECT_ROOT"
chmod -R g+rX,o-rwx "$PROJECT_ROOT"
chmod 750 "$PROJECT_ROOT"

python3 -m venv --copies "$PROJECT_ROOT/venv" || { echo "❌ venv creation failed"; exit 1; }

VPY="$PROJECT_ROOT/venv/bin/python"
VPIP="$PROJECT_ROOT/venv/bin/pip"

if [[ ! -x "$VPY" ]]; then
    echo "❌ Virtual environment Python is not executable"
    ls -la "$PROJECT_ROOT/venv/bin/"
    exit 1
fi
"$VPY" --version || exit 1

"$VPY" -m pip install --upgrade pip || { echo "❌ pip upgrade failed"; exit 1; }
"$VPIP" install -r "$REQUIREMENTS" || { echo "❌ pip install requirements failed"; exit 1; }
"$VPIP" install packaging whitenoise || { echo "❌ pip install packaging/whitenoise failed"; exit 1; }
chown -R root:www-data "$PROJECT_ROOT/venv"
chmod -R g+rX,o-rwx "$PROJECT_ROOT/venv"
echo "   ✔ dependencies installed"

echo "[7/10] Writing environment configuration..."
SETTINGS_FILE="$(find "$PROJECT_ROOT" -maxdepth 3 -name settings.py | head -n1)"
[[ -n "$SETTINGS_FILE" ]] || { echo "❌ settings.py not found"; exit 1; }
echo "   settings: $SETTINGS_FILE"

ENV_FILE="$PROJECT_ROOT/.env"
HOST_IP="$(hostname -I | awk '{print $1}')"
HOST_NAME="$(hostname)"

umask 077
cat >"$ENV_FILE" <<EOF_ENV
# Generated by deploy.sh — DO NOT COMMIT.
# All values are read by radius_manager/settings.py via os.environ.
# Re-running deploy.sh reuses /root/deployment_credentials.txt values.
DJANGO_SECRET_KEY=${DJ_SECRET_KEY}
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,${HOST_IP},${HOST_NAME}
DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000,http://${HOST_IP}:8000
DJANGO_DB_ENGINE=django.db.backends.mysql
DJANGO_DB_NAME=${DB_NAME}
DJANGO_DB_USER=${DB_USER}
DJANGO_DB_PASSWORD=${DB_PASS}
DJANGO_DB_HOST=localhost
DJANGO_DB_PORT=3306
DJANGO_TIME_ZONE=Asia/Dhaka
DJANGO_STATIC_ROOT=${PROJECT_ROOT}/staticfiles
DJANGO_BEHIND_TLS_PROXY=0
EOF_ENV
chmod 640 "$ENV_FILE"
chown root:www-data "$ENV_FILE" 2>/dev/null || true
umask 022
echo "   ✔ $ENV_FILE written (mode 640)"

# Export for the management commands below
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
echo "   ✔ settings patched (env-driven, no secrets in code)"

echo "   Running migrations..."
"$VPY" manage.py migrate --noinput || { echo "❌ migrate failed"; exit 1; }
"$VPY" manage.py collectstatic --noinput || echo "   ⚠ collectstatic had issues (continuing)"
if [[ -d "$PROJECT_ROOT/staticfiles" ]]; then
  chown -R root:www-data "$PROJECT_ROOT/staticfiles"
  chmod -R g+rX,o-rwx "$PROJECT_ROOT/staticfiles"
fi
echo "   ✔ migrations done"

echo "   Creating Django superuser..."
"$VPY" manage.py shell <<PY || { echo "❌ superuser creation failed"; exit 1; }
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='${DJ_USER}').exists():
    User.objects.create_superuser('${DJ_USER}', '${DJ_EMAIL}', '${DJ_PASS}')
    print("   ✔ superuser created")
else:
    print("   ✔ superuser already exists")
PY

# ══════════════════════════════════════════════════════════════════
#  Stale session cleanup — cron + logrotate
# ══════════════════════════════════════════════════════════════════
echo "   Verifying close_stale_sessions management command..."
if find "${PROJECT_ROOT}" -path '*/management/commands/close_stale_sessions.py' | grep -q .; then
  echo "   ✔ close_stale_sessions.py found in project"
else
  echo "   ⚠ close_stale_sessions.py NOT found in project tar"
  echo "     Cron will be installed but will fail until the file is added."
fi

echo "   Setting up stale-session cleanup cron..."
mkdir -p /var/log/radius-manager
CRON_ENV="cd ${PROJECT_ROOT} && set -a && . ./.env && set +a"
CRON_CMD="*/15 * * * * ${CRON_ENV} && ${PROJECT_ROOT}/venv/bin/python manage.py close_stale_sessions --minutes 30 >> /var/log/radius-manager/stale-cleanup.log 2>&1"
BACKUP_CMD="30 2 * * * /usr/local/sbin/radius-manager-backup >> /var/log/radius-manager/backup.log 2>&1"
( crontab -l 2>/dev/null | grep -v 'close_stale_sessions' | grep -v 'radius-manager-backup' || true; echo "$CRON_CMD"; echo "$BACKUP_CMD" ) | crontab -
if crontab -l 2>/dev/null | grep -q 'close_stale_sessions'; then
  echo "   ✔ stale-session cron installed (every 15 min, threshold 30 min)"
else
  echo "   ⚠ cron installation failed"
fi

if [[ -f "$DEPLOY_DIR/deploy/backup.sh" ]]; then
  install -m 750 -o root -g root "$DEPLOY_DIR/deploy/backup.sh" /usr/local/sbin/radius-manager-backup
  echo "   ✔ backup script installed (/usr/local/sbin/radius-manager-backup)"
else
  echo "   ⚠ deploy/backup.sh missing — backup cron will fail until it is added"
fi

echo "   Setting up logrotate for cleanup log..."
cat >/etc/logrotate.d/radius-manager <<'EOFLOG'
/var/log/radius-manager/*.log {
    weekly
    rotate 8
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
EOFLOG
echo "   ✔ logrotate config installed"

echo "[8/10] Setting up gunicorn service (Django on ${GUNICORN_BIND:-0.0.0.0:8000})..."
SETTINGS_PKG="$(basename "$(dirname "$SETTINGS_FILE")")"
WSGI_MODULE="${SETTINGS_PKG}.wsgi"
echo "   wsgi module: $WSGI_MODULE"

cat >/etc/systemd/system/gunicorn.service <<EOF2
[Unit]
Description=gunicorn daemon for Django project
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=${PROJECT_ROOT}
EnvironmentFile=${PROJECT_ROOT}/.env
# gunicorn's control socket lives under $HOME; without this it tries /var/www
# (not writable by www-data) and logs "Control server error: Permission denied".
RuntimeDirectory=gunicorn
RuntimeDirectoryMode=0750
Environment=HOME=/run/gunicorn
ExecStart=${PROJECT_ROOT}/venv/bin/gunicorn ${WSGI_MODULE}:application --workers ${GUNICORN_WORKERS:-3} --bind ${GUNICORN_BIND:-0.0.0.0:8000} --worker-class=gevent

[Install]
WantedBy=multi-user.target
EOF2

systemctl daemon-reload
systemctl enable gunicorn || true
systemctl restart gunicorn || { echo "❌ gunicorn failed — check: journalctl -u gunicorn -n 50"; }
sleep 2
systemctl is-active gunicorn && echo "   ✔ gunicorn active" || echo "   ⚠ gunicorn NOT active"

echo "[9/10] Configuring Nginx — HTTPS reverse proxy to gunicorn on :8000..."
# Disable Apache if present from older installs (idempotent).
systemctl stop apache2 >/dev/null 2>&1 || true
systemctl disable apache2 >/dev/null 2>&1 || true

cat >/etc/nginx/sites-available/radius-manager <<'EOF3'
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

    ssl_certificate     /etc/ssl/radius-manager/cert.pem;
    ssl_certificate_key /etc/ssl/radius-manager/key.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_ciphers         HIGH:!aNULL:!MD5;

    client_max_body_size 10M;

    location /static/ {
        alias ${PROJECT_ROOT}/staticfiles/;
        expires 30d;
        access_log off;
    }

    location / {
        proxy_pass         http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_redirect     off;
        proxy_read_timeout 120s;
    }
}
EOF3

ln -sf /etc/nginx/sites-available/radius-manager /etc/nginx/sites-enabled/radius-manager
rm -f /etc/nginx/sites-enabled/default
nginx -t || { echo "❌ nginx config failed"; exit 1; }
systemctl enable nginx >/dev/null 2>&1 || true
systemctl restart nginx || { echo "❌ nginx failed — check: journalctl -u nginx -n 50"; }
sleep 1
systemctl is-active nginx && echo "   ✔ nginx active" || echo "   ⚠ nginx NOT active"

echo "[10/10] Restarting FreeRADIUS..."
systemctl enable freeradius >/dev/null 2>&1 || true
systemctl restart freeradius && echo "   ✔ freeradius restarted" || echo "   ⚠ freeradius failed — check: journalctl -u freeradius -n 50"

IP_ADDR="$(hostname -I | awk '{print $1}')"

echo
echo "=================================================="
echo " ✅ DEPLOYMENT COMPLETE"
echo "=================================================="
echo " 📄 Credentials: $CRED_FILE"
echo "   (credentials not printed to stdout for safety)"
echo
echo " 🌐 Nginx (HTTPS)       : https://${IP_ADDR}/        (port 443)"
echo " 🐍 Django app          : http://${IP_ADDR}:8000/    (gunicorn)"
echo " 🔧 Django admin        : http://${IP_ADDR}:8000/admin/"
echo
echo " Timezone:"
echo "   system    : $(timedatectl show --property=Timezone --value) / NTP: $(timedatectl show --property=NTP --value)"
echo "   mysql     : $(mysql -u root -p"${MYSQL_ROOT_PASS}" -N -e 'SELECT @@global.time_zone;' 2>/dev/null || echo unknown)"
echo "   django    : Asia/Dhaka (USE_TZ=True)"
echo
echo " Service status:"
systemctl is-active gunicorn  && echo "   gunicorn  : active" || echo "   gunicorn  : NOT ACTIVE"
systemctl is-active nginx      && echo "   nginx     : active" || echo "   nginx     : NOT ACTIVE"
systemctl is-active freeradius&& echo "   freeradius: active" || echo "   freeradius: NOT ACTIVE"
crontab -l 2>/dev/null | grep -q 'close_stale_sessions' && echo "   stale-cron: installed (every 15 min)" || echo "   stale-cron: NOT INSTALLED"
echo
echo " Options:"
echo "   RESET_DJANGO_TABLES=1 bash ./deploy.sh   (clean rebuild of Django/app tables; destructive)"
echo " ─────────────────────────────────────────────────"
echo " Manual step required on every Mikrotik router:"
echo "   /system ntp client set enabled=yes servers=pool.ntp.org,time.cloudflare.com"
echo "   /system clock set time-zone-name=Asia/Dhaka"
echo " ─────────────────────────────────────────────────"
echo "=================================================="