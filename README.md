# FreeRADIUS Manager - Single Bundle (No tar)

This folder is a plain-file deploy bundle (no `*.tar` required).

## Structure

- `deploy.sh` - main installer (run as root/sudo)
- `app/` - Django project source
  - `manage.py`
  - `radius_manager/` - Django settings/urls/wsgi/asgi
  - `radius_auth/` - app code, models, admin, migrations, management commands
  - `requirements.txt`
- `freeradius/` - FreeRADIUS config overlay (auto-detected config dir: `/etc/freeradius/3.0`, `3.2`, ...)
- `web/index.html` - Apache landing/403 page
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

- Installs system packages (MySQL, FreeRADIUS, Apache, Python build deps)
- Configures MySQL DB/user and imports FreeRADIUS default schema
- Copies `app/` to `/opt/radius_manager`, creates venv, installs requirements
- Writes `/opt/radius_manager/.env` (mode 640) — secrets stay out of code
- Runs migrations, collectstatic, creates admin user
- Sets up gunicorn (`www-data`, `:8000`), Apache (`:80`), FreeRADIUS
  (`read_clients = yes`, NAS list from Django), stale-session cron
- Installs daily backup cron (02:30, 14-day retention)

## Credentials / Access

- Credentials: `/root/deployment_credentials.txt`
- Django Admin: `http://<server-ip>:8000/admin/`
- App: `http://<server-ip>:8000/`
- Health probe: `http://<server-ip>:8000/healthz`

Env override: `sudo MYSQL_ROOT_PASS=<value> bash ./deploy.sh` (nahole cred file
theke reuse, tarpor random 24-char generate hoy). `GUNICORN_BIND` /
`GUNICORN_WORKERS` diye gunicorn customize kora jay.

## Security

Secret rotation, git-history purge, TLS, firewall steps: `docs/SECURITY.md`
(live server-e `deploy/rotate-secrets.sh` + `deploy/harden.sh` ache).

## Rerun / Reset

- Rerun reuses existing creds from `/root/deployment_credentials.txt` when present.
- Destructive Django/app table rebuild:

```bash
sudo RESET_DJANGO_TABLES=1 bash ./deploy.sh
```

## Notes

- This is still a system-level installer (needs root, apt, systemd).
- `deploy.sh` keeps legacy tar fallback support if tar files are present.
