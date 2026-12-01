# FastAPI migration scaffold (strangler pattern)
# Runs alongside Django until feature parity, then Django is retired.

## Run locally
```bash
cd app_fastapi
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp ../app/.env.example .env   # adjust DATABASE_URL
uvicorn app.main:app --reload --port 8001
```

## Tests
```bash
cd app_fastapi
pytest -q
```

## Status
- healthz + RadUser/Nas read endpoints only.
- NT-hash generation, admin UI, CoA, reports NOT yet migrated.
- Schema is shared with FreeRADIUS (managed=False style); migrations via Alembic (not wired yet).