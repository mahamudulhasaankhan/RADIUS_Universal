#!/usr/bin/env python3
"""
Migrate RADIUS data from MySQL to PostgreSQL.

Prerequisites (run on the server during a maintenance window):
  1. PostgreSQL installed, 'radius' DB + 'radius' role created.
  2. FreeRADIUS postgres schema imported:
       sudo -u postgres psql -d radius -f /etc/freeradius/mods-config/sql/main/postgresql/schema.sql
  3. Django migrations applied against Postgres:
       cd /opt/radius_manager && set -a && . ./.env.pg && set +a
       ./venv/bin/python manage.py migrate
  4. Install deps:  pip install pymysql psycopg[binary]
  5. Take a backup first (mysqldump).

Usage:
  MYSQL_PASS=... PG_PASS=... python3 migrate-mysql-to-postgres.py

Env vars:
  MYSQL_HOST (default localhost), MYSQL_PORT (3306), MYSQL_USER, MYSQL_PASS, MYSQL_DB (radius)
  PG_HOST (default localhost), PG_PORT (5432), PG_USER, PG_PASS, PG_DB (radius)
"""
import os
import sys

try:
    import pymysql
    import psycopg
except ImportError as e:
    print("Missing dependency:", e)
    print("pip install pymysql psycopg[binary]")
    sys.exit(1)

MYSQL = dict(
    host=os.getenv("MYSQL_HOST", "localhost"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "radius"),
    password=os.getenv("MYSQL_PASS", ""),
    database=os.getenv("MYSQL_DB", "radius"),
    charset="utf8mb4",
)
PG = dict(
    host=os.getenv("PG_HOST", "localhost"),
    port=int(os.getenv("PG_PORT", "5432")),
    user=os.getenv("PG_USER", "radius"),
    password=os.getenv("PG_PASS", ""),
    dbname=os.getenv("PG_DB", "radius"),
)

mysql = pymysql.connect(**MYSQL)
pg = psycopg.connect(**PG)
pg.autocommit = False

with mysql.cursor() as mc, pg.cursor() as pc:
    mc.execute("SHOW TABLES")
    tables = [r[0] for r in mc.fetchall()]
    print("Tables to migrate:", tables)

    # Cache target column types for type-aware conversion
    def pg_col_types(table):
        pc.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=%s", (table,))
        return {r[0]: r[1] for r in pc.fetchall()}

    for t in tables:
        mc.execute(f"SELECT * FROM `{t}`")
        cols = [d[0] for d in mc.description]
        rows = mc.fetchall()
        if not rows:
            print(f"  {t}: 0 rows, skip")
            continue
        types = pg_col_types(t)
        converted = []
        for row in rows:
            new = []
            for c, v in zip(cols, row):
                dt = types.get(c, "")
                if v is None:
                    new.append(None)
                elif dt == "boolean" and isinstance(v, int):
                    new.append(bool(v))
                elif dt in ("bytea",) and isinstance(v, (str,)):
                    new.append(v.encode())
                else:
                    new.append(v)
            converted.append(tuple(new))
        col_list = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join(["%s"] * len(cols))
        sql = f'INSERT INTO "{t}" ({col_list}) VALUES ({placeholders}) ON CONFLICT DO NOTHING'
        pc.executemany(sql, converted)
        pg.commit()
        print(f"  {t}: {len(rows)} rows migrated")

    # Reset sequences for bigserial/bigint primary keys
    for t in tables:
        try:
            pc.execute(f"""
                SELECT setval(pg_get_serial_sequence('{t}', 'id'),
                       COALESCE((SELECT MAX(id) FROM "{t}"), 1))
                WHERE pg_get_serial_sequence('{t}', 'id') IS NOT NULL
            """)
        except Exception:
            pass
    pg.commit()

mysql.close()
pg.close()
print("Migration complete.")