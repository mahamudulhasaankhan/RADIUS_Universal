# Project Patterns

## Runtime architecture
- FreeRADIUS owns RADIUS packet processing and its SQL tables (`radcheck`, `radreply`, `radacct`, `nas`, etc.).
- FastAPI is the management app; the primary UI is custom Jinja2, with SQLAdmin temporarily retained as a fallback at `/sqladmin`.
- PostgreSQL is shared by FreeRADIUS and FastAPI; FreeRADIUS schema is maintained from the matching package schema.
- Uvicorn runs as `www-data`; nginx terminates HTTPS and proxies to `127.0.0.1:8000`.

## Layout
```text
app_fastapi/                 FastAPI source, models, API routers, admin UI
app_fastapi/alembic/          schema migrations
freeradius/                   FreeRADIUS overlay
 deploy/                      installer service and operations scripts
docs/                         project documentation
```

## Security
- Secrets only in root-managed `/opt/radius_manager/.env` and `/root/deployment_credentials.txt`, never in Git.
- Admin UI and `/api/*` require admin authentication; health check is intentionally public and returns no secrets.
- Keep nginx HTTPS enabled; replace the self-signed certificate with a trusted certificate for production.
- Do not expose PostgreSQL port 5432 to the public network.
- Never use SQLAdmin/API responses to expose NAS shared secrets or stored password hashes.

## Database changes
- App-owned tables and extension columns use Alembic.
- FreeRADIUS-owned SQL tables are not renamed or casually altered.
- Take and verify a database backup before schema changes. Downgrades are intentionally non-destructive.

## Verification
- Run `cd app_fastapi && pytest -q`.
- Run `python -m compileall -q app_fastapi/app app_fastapi/alembic`.
- Validate deploy script with `bash -n deploy.sh` before release.
