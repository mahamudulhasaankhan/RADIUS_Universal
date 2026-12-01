# FreeRADIUS Manager - Single Bundle (No tar)

This folder is a plain-file deploy bundle (no `*.tar` required).

## Structure

- `deploy.sh` - main installer (run as root/sudo)
- `app/` - Django project source
  - `manage.py`
  - `radius_manager/` - Django settings/urls/wsgi/asgi
  - `radius_auth/` - app code, models, admin, migrations, management commands
  - `requirements.txt`
- `freeradius/` - FreeRADIUS 3.0 config overlay (copied to `/etc/freeradius/3.0`)
- `web/index.html` - Apache landing/403 page
- `deploy/` - service/reference files (e.g. gunicorn unit reference)
- `docs/` - project memory (CHANGELOG/DECISIONS/PATTERNS/MCP setup)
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
- Patches Django settings for DB/timezone/static/whitenoise
- Runs migrations, collectstatic, creates admin user
- Sets up gunicorn (`:8000`), Apache (`:80`), FreeRADIUS, stale-session cron

## Credentials / Access

- Credentials: `/root/deployment_credentials.txt`
- Django Admin: `http://<server-ip>:8000/admin/`
- App: `http://<server-ip>:8000/`

## Rerun / Reset

- Rerun reuses existing creds from `/root/deployment_credentials.txt` when present.
- Destructive Django/app table rebuild:

```bash
sudo RESET_DJANGO_TABLES=1 bash ./deploy.sh
```

## Notes

- This is still a system-level installer (needs root, apt, systemd).
- `deploy.sh` keeps legacy tar fallback support if tar files are present.
