# RADIUS Manager

FreeRADIUS + FastAPI management app with PostgreSQL storage and nginx TLS proxy.
The project is designed for Ubuntu/Debian servers with systemd. The FastAPI app manages records and admin tasks; FreeRADIUS remains the RADIUS protocol engine.

## Stack
- FreeRADIUS 3.x — authentication and accounting (UDP 1812/1813)
- FastAPI + custom Jinja2 UI — management portal and API
- PostgreSQL — FreeRADIUS schema plus application tables
- Uvicorn + nginx — app service and HTTPS reverse proxy

## Install
```bash
git clone https://github.com/mahamudulhasaankhan/RADIUS_Universal.git
cd RADIUS_Universal
sudo bash ./deploy.sh
```

Installer prerequisites: Ubuntu/Debian, systemd, internet access, and sudo/root. It installs PostgreSQL, FreeRADIUS, nginx, and Python dependencies; creates the PostgreSQL schema/app role; installs the FastAPI service; configures a self-signed HTTPS certificate; and enables a nightly backup.

Credentials are generated and saved to `/root/deployment_credentials.txt` (mode 600). The installer does not print passwords. HTTPS uses a self-signed certificate by default; install a trusted certificate for public production access. Firewall rules are not changed automatically.

## Access
- Admin UI: `https://<server-ip>/` (root-mounted; login at `/login`)
- Legacy `/admin/` path redirects to the root admin UI.
- Health: `https://<server-ip>/healthz`
- API docs: `https://<server-ip>/docs` (API endpoints require HTTP Basic admin authentication)
- FreeRADIUS: UDP 1812 auth, UDP 1813 accounting

The custom UI uses the preserved admin credentials via a secure session; `/api/*` uses the same credentials with HTTP Basic. Keep the admin password private and use HTTPS.

## RADIUS provisioning
The custom UI supports create/edit/delete for users, NAS, groups, permissions, calling-station IDs, and permission profiles; accounting and active sessions stay read-only. User credentials synchronize to FreeRADIUS `radcheck`, and inactive managed users are rejected. FreeRADIUS reads NAS clients from PostgreSQL with `read_clients = yes`.

## Operations
```bash
sudo systemctl status radius-manager freeradius postgresql nginx
sudo journalctl -u radius-manager -n 100 --no-pager
sudo journalctl -u freeradius -n 100 --no-pager
sudo /usr/local/sbin/radius-manager-backup
sudo bash ./deploy/rotate-secrets.sh
```

Backups are stored under `/var/backups/radius-manager` with 14-day retention. Before any restore or schema cleanup, take an additional backup and verify it.

## Project layout
- `app_fastapi/` — FastAPI custom UI, CRUD routes, SQLAlchemy models, and Alembic migrations
- `freeradius/` — FreeRADIUS config overlay
- `deploy.sh` — installer/deployer
- `deploy/` — systemd unit and operations scripts
- `docs/` — architecture, decisions, security, feature notes, and changelog
- `.github/workflows/ci.yml` — FastAPI tests

Django has been removed from the runtime and source tree. Historical Django tables are intentionally retained in PostgreSQL for data preservation; remove them only after a separately reviewed backup/retention decision.
