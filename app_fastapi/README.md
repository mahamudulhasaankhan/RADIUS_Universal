# FastAPI application

This is the active management app. SQLAdmin serves the browser admin UI at `/` (login at `/login`) to preserve the previous portal layout; `/admin/` redirects to the root UI. JSON endpoints are under `/api/` and use HTTP Basic credentials from `ADMIN_USER` / `ADMIN_PASS`. Use HTTPS for all non-local access.

## Local development
```bash
cd app_fastapi
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # set DATABASE_URL and long random admin secrets
uvicorn app.main:app --reload --port 8000
```

## Tests
```bash
pytest -q
```

## Schema
FreeRADIUS-owned tables stay under FreeRADIUS schema control. Alembic migration `0001_fastapi_baseline` creates the app-owned tables and adds `nas.device_group` if absent. Application startup does not call `metadata.create_all`.
