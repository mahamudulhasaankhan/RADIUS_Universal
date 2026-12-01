# FreeRADIUS Manager - Single Bundle (No tar)

This folder is a plain-file deploy bundle (no `*.tar` required).

## Structure

- `deploy.sh` - main installer (run as root/sudo)
- `app_fastapi/` - FastAPI application (primary)
  - `app/main.py` - FastAPI app + sqladmin
  - `app/models.py` - SQLAlchemy models
  - `app/routers/` - API endpoints
  - `alembic/` - migrations
- `legacy/django/` - retired Django app (reference only)
- `freeradius/` - FreeRADIUS config overlay (auto-detected config dir: `/etc/freeradius/3.0`, `3.2`, ...)
- `web/index.html` - legacy landing page (unused with Nginx)
- `deploy/` - service/reference files + operational scripts
  - `apply-live.sh` - one-shot: backup → import clients → deploy → rotate → harden
  - `import-clients.sh` - existing `clients.conf` NAS entries → `nas` SQL table
  - `tls-selfsigned.sh` - self-signed HTTPS (:443) + gunicorn localhost bind
  - `backup.sh` - DB/config backup (installed as `/usr/local/sbin/radius-manager-backup`)
  - `rotate-secrets.sh` - rotate SECRET_KEY + MySQL app password
  - `harden.sh` - UFW + fail2ban
- `docs/` - project memory + `SECURITY.md` + `ROADMAP.md`
- `.github/workflows/ci.yml` - CI (Django check + tests)
- `opencode.jsonc`, `.mcp.json` - MCP config baselines (safe defaults, no secrets)

## Install

```bash
cd /path/to/RADIUS_Universal
sudo bash ./deploy.sh
```

## What deploy does

- Installs system packages (PostgreSQL, FreeRADIUS, nginx, Python build deps)
- Configures PostgreSQL DB/user and imports FreeRADIUS default schema
- Copies `app/` to `/opt/radius_manager`, creates venv, installs requirements
- Writes `/opt/radius_manager/.env` (mode 640) — secrets stay out of code
- Runs migrations, collectstatic, creates admin user
- Sets up uvicorn (`www-data`, `:8000`), Nginx (`:80`/`:443`), FreeRADIUS
  (`read_clients = yes`, NAS list from Django), stale-session cron
- Installs daily backup cron (02:30, 14-day retention)

## Credentials / Access

- Credentials: `/root/deployment_credentials.txt`
- Django Admin: `http://<server-ip>:8000/admin/`
- App: `http://<server-ip>:8000/`
- Health probe: `http://<server-ip>:8000/healthz` (both `/healthz` and `/healthz/`)

## RADIUS provisioning (required before users can log in)

FreeRADIUS enforces two SQL-side checks, so a newly created user is rejected with
`User not allowed on this NAS` until both are set:

1. `nas` row for the device: `nasname = <NAS IP>`, `secret = <shared secret>`,
   `device_group = <group>` (with `read_clients = yes` this is also the client list).
2. `naspermission` row for the user: `username`, `devicegroup = <same group>`,
   `permission_level` non-empty (e.g. `Mikrotik-Read`).

Add the NAS in Django admin first, then the device permission. After adding or
editing NAS entries run `sudo systemctl restart freeradius` (clients are loaded
at startup).

Env override: `sudo MYSQL_ROOT_PASS=<value> bash ./deploy.sh` (nahole cred file
theke reuse, tarpor random 24-char generate hoy). `GUNICORN_BIND` /
`GUNICORN_WORKERS` diye gunicorn customize kora jay.

## Security

Secret rotation, git-history purge, TLS, firewall steps: `docs/SECURITY.md`
(live server-e `deploy/rotate-secrets.sh` + `deploy/harden.sh` + `deploy/tls-selfsigned.sh` ache).

## Firewall / IP allowlist

- App-level: Django admin → **Site Settings** → `Allowed IPs` (comma-separated IPs/CIDRs, blank = allow all). Immediate effect, no restart.
- CLI (no admin needed): `python manage.py set_allowed_ips 10.0.0.5 192.168.1.0/24` (or `--clear`).
- OS-level (UFW, root): `sudo python manage.py sync_firewall` (dry-run) then `sudo python manage.py sync_firewall --apply`. SSH (port 22) is always allowed first to avoid lockout; if `allowed_ips` is blank, ports 80/443 stay open to all.
- Auto-apply: Site Settings save hole Django post_save signal diye `sudo sync_firewall --apply` chalano hoy (sudoers rule lagbe, niche deya). Admin-e "Apply firewall (UFW)" action button-ew ache.

## Rerun / Reset

- Rerun reuses existing creds from `/root/deployment_credentials.txt` when present.
- Destructive Django/app table rebuild:

```bash
sudo RESET_DJANGO_TABLES=1 bash ./deploy.sh
```

## Notes

- This is still a system-level installer (needs root, apt, systemd).
- `deploy.sh` keeps legacy tar fallback support if tar files are present.
