# Changelog

Project-er changes/plans/worklog history ei file-e thakbe. Purono `.agents/project-log/WORKLOG.md` theke entries migrate kora hoyeche.

## Entry Format

```md
### YYYY-MM-DD - Short title
- Type: Plan | Change | Note
- Status: Planned | Approved | In Progress | Done | Cancelled
- Summary:
  - ...
- Files:
  - ...
- Verification:
  - ...
```

## Entries

### 2026-12-02 - Fix git MCP failing on 2026-07-28 protocol handshake
- Type: Change
- Status: Done
- Summary:
  - Root cause: OpenCode default `auto` protocol probing selected `2026-07-28` for `mcp-server-git 2026.11.27`, but the server's `initialize` only accepts revisions up to `2025-11-25`; the handshake was rejected.
  - Fix: added `"protocol": "legacy"` to the `git` server in `opencode.jsonc`, which skips the probe and uses classic `initialize`.
  - Filesystem/memory servers were unaffected and stayed connected.
- Files:
  - `opencode.jsonc`
  - `docs/MCP_SETUP.md`
  - `docs/CHANGELOG.md`
- Verification:
  - Direct JSON-RPC probe: `initialize` with `2026-07-28` -> server replies `2025-11-25`; `initialize` with `2025-11-25` accepted.
  - `opencode mcp list` -> git connected (14 tools); log shows `mcp connected server=git`.

### 2026-12-02 - Enable custom UI CRUD and remove SQLAdmin
- Type: Change
- Status: Done
- Summary:
  - Implemented write forms for users, NAS, groups, permissions, Calling Station IDs, site settings, and permission profiles; accounting/session logs stay read-only.
  - User create/password/update/disable/delete syncs NT-Password to FreeRADIUS `radcheck`; disabled managed users are rejected. Renames move `radcheck`/`radreply`/`radusergroup` and policy rows; deletes leave `radacct` history intact.
  - Added standalone backfill/stale-session maintenance commands and replaced the obsolete Django cron with `app.maintenance close-stale-sessions`.
  - SQLAdmin dependency, module, and `/sqladmin` fallback removed; stale Django cron removed from the installer.
- Files:
  - `app_fastapi/app/ui.py`, `app_fastapi/app/services/users.py`, `app_fastapi/app/maintenance.py`, `app_fastapi/app/templates/form.html`
  - `freeradius/mods-config/sql/main/postgresql/queries.conf`, `freeradius/sites-available/default`, `deploy.sh`
- Verification:
  - FastAPI tests: 23 passed (user lifecycle, maintenance, UI CRUD, CSRF enforcement, page rendering).
  - Live deploy: services active, `/healthz` 200, `/sqladmin` 404, all list/new/edit pages 200.
  - Live RADIUS: throwaway user accepted with matching Calling-Station-ID, rejected with a wrong Calling-Station-ID, rejected after disabling, and all auth/policy rows removed on delete; `radacct` untouched. Test rows cleaned afterward.


### 2026-12-01 - Add custom read-only Jinja2 admin preview
- Type: Change
- Status: Done
- Summary:
  - Replaced the primary SQLAdmin UI with custom FastAPI/Jinja2 pages matching the former grouped portal layout.
  - Added read-only dashboard, users, NAS, permissions, device groups, calling-station IDs, online sessions, accounting, and site settings views.
  - Preserved admin session login; SQLAdmin is temporarily available at `/sqladmin` as a fallback.
  - Hidden password hashes and NAS secrets; static assets served locally without external CDN.
- Files:
  - `app_fastapi/app/ui.py`, `app_fastapi/app/main.py`, `app_fastapi/app/templates/`, `app_fastapi/app/static/`
  - `README.md`, `docs/`, `app_fastapi/requirements.txt`
- Verification:
  - FastAPI tests: 10 passed.
  - Live login succeeded; root dashboard, all read-only sections, CSS, SQLAdmin fallback, and health endpoint returned 200.


### 2026-12-01 - Restore root-mounted admin and legacy login credentials
- Type: Fix
- Status: Done
- Summary:
  - SQLAdmin is mounted at `/` to match the previous Django portal layout; `/login` is the login route and legacy `/admin/` links redirect to root.
  - Restored FastAPI admin username/password from the protected pre-migration Django credentials file; password was not printed.
- Files:
  - `app_fastapi/app/main.py`, `app_fastapi/app/admin.py`
  - `README.md`, `app_fastapi/README.md`, `docs/CHANGELOG.md`
- Verification:
  - Existing username/password login succeeded and issued a session cookie.
  - `/` redirects to `/login`; `/login` returns 200; `/healthz` returns 200.
  - FastAPI tests: 9 passed.

### 2026-12-01 - Redirect portal root to FastAPI admin
- Type: Change
- Status: Done
- Summary:
  - Added `/` → `/admin/` redirect so the server IP opens the admin login instead of returning FastAPI 404.
- Files:
  - `app_fastapi/app/main.py`
  - `app_fastapi/tests/test_root.py`
  - `docs/CHANGELOG.md`
- Verification:
  - FastAPI tests: 7 passed.
  - Live `https://10.10.10.196/` returns 302 to `/admin/`; `/admin/login` and `/healthz` return 200.

### 2026-12-01 - Remove Django runtime and switch live portal to FastAPI
- Type: Change
- Status: Done
- Summary:
  - Django source and runtime dependencies removed from the active repository; FastAPI + SQLAdmin is the sole management runtime.
  - Live Uvicorn systemd service replaces Gunicorn; nginx proxies HTTPS to it. Legacy Gunicorn unit removed.
  - Admin UI login and `/api/*` require credentials; health endpoint remains public.
  - Alembic baseline and FreeRADIUS schema ownership are separated.
  - Historical Django tables are intentionally retained in PostgreSQL for data preservation, not used by FastAPI.
  - Installer, backup, TLS, secret-rotation and firewall documentation updated for FastAPI/PostgreSQL.
- Files:
  - `app_fastapi/`, `deploy.sh`, `deploy/`, `.github/workflows/ci.yml`, `README.md`, `docs/`
- Verification:
  - FastAPI tests: 6 passed.
  - Live DB model counts passed; Alembic upgrade succeeded.
  - Live `/healthz`, `/admin/login`, authenticated `/api/users`, `/api/nas`, `/api/reports/top-users` returned 200; unauthenticated API returned 401.
  - Live services: radius-manager, FreeRADIUS, PostgreSQL, nginx active; MySQL and Gunicorn inactive/removed.
  - Backup script test succeeded. Root-only backups and Django rollback snapshot retained.

### 2026-12-01 - Complete live cutover + FastAPI parity scaffold
- Type: Change
- Status: Done
- Summary:
  - Live MySQL → PostgreSQL cutover completed (data migrated, FreeRADIUS + Django on Postgres).
  - MySQL service stopped + disabled; backup retained.
  - FastAPI scaffold extended: NT-hash util, /api/auth/verify, /api/reports/top-users, RadCheck/RadAcct models.
  - Alembic initialized (env.py wired to Base.metadata).
  - EAP-TLS / MAC auth documented (docs/FREERADIUS_FEATURES.md + policy.d/mac-auth).
- Files:
  - `app_fastapi/` (utils, routers, models, alembic)
  - `docs/FREERADIUS_FEATURES.md`, `freeradius/policy.d/mac-auth`
  - `docs/CHANGELOG.md`

### 2026-12-01 - Migrate data plane to PostgreSQL + FastAPI scaffold
- Type: Change
- Status: In Progress
- Summary:
  - Django app DB engine default mysql→postgresql (psycopg); .env/CI updated.
  - FreeRADIUS sql module dialect mysql→postgresql, port 5432.
  - deploy.sh: postgresql + freeradius-postgresql, DB/user creation, schema import; nginx already.
  - New `app_fastapi/` scaffold (FastAPI + SQLAlchemy) with healthz + RadUser/Nas endpoints and tests (3 passing).
  - gunicorn workers default 3→2 for process reduction.
- Files:
  - `app/requirements.txt`, `app/radius_manager/settings.py`, `app/.env.example`
  - `freeradius/mods-available/sql`, `deploy.sh`, `.github/workflows/ci.yml`
  - `app_fastapi/` (new), `README.md`
- Verification:
  - `python manage.py check` passes (SQLite fallback).
  - `app_fastapi` pytest: 3 passed.
  - deploy.sh not executed (no root); needs host review.
- Next:
  - FastAPI parity (admin UI, CoA, reports), Alembic migrations, cutover.


### 2026-12-01 - Live rollout: secrets, TLS, auth verification
- Type: Change
- Status: Done
- Summary:
  - Live server (`10.10.10.196`) e `deploy/apply-live.sh` chala: backup → `deploy.sh` → `rotate-secrets.sh`.
  - Self-signed HTTPS enable kora hoyeche (`deploy/tls-selfsigned.sh`): Apache `:443` reverse proxy, gunicorn `127.0.0.1:8000` e bind, `DJANGO_BEHIND_TLS_PROXY=1`.
  - MySQL app password + Django `SECRET_KEY` rotate; MySQL **root** password o rotate (purono fixed value bondho).
  - `/healthz` catch-all redirect fix — `path('healthz')` + `path('healthz/')` duitai kaj kore.
  - FreeRADIUS auth end-to-end verify: PAP/MSCHAP `Access-Accept`, wrong password + `is_active=0` reject.
  - Firewall (`harden.sh`) user request onujayi akhon enable kora hoyni.
  - Gunicorn control socket `HOME=/run/gunicorn` + `RuntimeDirectory` diye fix (age `/var/www/.gunicorn` permission error dicchilo).
  - Self-signed cert-e `basicConstraints=CA:FALSE` + Apache global `ServerName` — SSL warning-free.
  - Backup script-e `--no-tablespaces` + `MYSQL_PWD` (MySQL 8 `PROCESS` privilege warning + command-line password exposure fix); backup test-run kora hoyeche.
  - `SiteSettings` singleton model + admin section add (site_name, default_permission_level, session_idle_minutes, maintenance_mode); `healthz` maintenance-aware (503 when on); 3 tests.
  - Firewall IP allowlist: `SiteSettings.allowed_ips` (comma-separated IPs/CIDRs, blank = allow all) + `IPAllowlistMiddleware` (X-Forwarded-For aware behind Apache); `/healthz`, `/static/`, `/media/` exempt; 5 tests.
- Files:
  - `app/radius_manager/urls.py`
  - `README.md`
  - `docs/CHANGELOG.md`
- Verification:
  - `curl -k https://127.0.0.1/healthz` -> `{"status":"ok"}`; `https://10.10.10.196/admin/` -> 200.
  - `ss -tlnp`: `:443` open, `:8000` loopback-only, `:22`/`:80` open.
  - `radtest` PAP/MSCHAP accept, wrong/disabled reject; temporary test rows cleanup-er por `radusers=0 nas=0 naspermission=0`.
  - Tests 7/7 pass, `manage.py check` clean.

### 2026-12-01 - Fix MCP servers failing with NotFound (npx/uvx)
- Type: Change
- Status: Done
- Summary:
  - Root cause 1: Node.js/npm/npx install kora chilo na, tai `ChildProcess.spawn (npx ...)` ENOENT/NotFound dicchilo — filesystem, git, memory teeni-i fail korchilo.
  - Root cause 2: `@modelcontextprotocol/server-git` npm-e exist kore na (404). Official git server Python-e: `mcp-server-git` (PyPI).
  - Node.js v26.14.0 LTS + `uv` user-local (`~/.local/bin`) install kora hoyeche.
  - `opencode.jsonc`/`.mcp.json`-e git server `uvx mcp-server-git --repository .`-e switch kora hoyeche.
  - Background service shell PATH inherit kore na, tai `opencode service set env PATH` diye `~/.local/bin` add kora hoyeche.
- Files:
  - `opencode.jsonc`
  - `.mcp.json`
  - `docs/MCP_SETUP.md`
  - `docs/CHANGELOG.md`
- Verification:
  - `opencode mcp list` -> filesystem connected, git connected (14 tools), memory connected.
  - `git_log` MCP tool diye commit history read kora geche.
  - Log-e `mcp connect failed` ar nei; `mcp connected server=git tools=14`.


### 2026-12-01 - Add project worklog
- Type: Plan/Change
- Status: Done
- Summary:
  - `.agents/project-log/WORKLOG.md` create kora hoyechilo simple Plans/Changes/Notes template diye.
  - `AGENTS.md`-e rule add kora hoyechilo: plan/changes worklog-e save hobe, log update-er jonno permission lagbe na.
- Files:
  - `.agents/project-log/WORKLOG.md`
  - `AGENTS.md`
- Verification:
  - Files exist korechilo ebong requested template/rule chilo.

### 2026-12-01 - Structured docs memory + MCP setup
- Type: Plan/Change
- Status: Done
- Summary:
  - `docs/` folder-e structured memory files add kora hoyeche: `CHANGELOG.md`, `DECISIONS.md`, `PATTERNS.md`, `MCP_SETUP.md`.
  - Existing `.agents/project-log/WORKLOG.md` content `docs/CHANGELOG.md`-e migrate kora hoyeche.
  - MCP config files add kora hoyeche: `opencode.jsonc`, `.mcp.json`.
  - Git repo init kora hoyeche ebong `.gitignore` add kora hoyeche.
- Files:
  - `docs/CHANGELOG.md`
  - `docs/DECISIONS.md`
  - `docs/PATTERNS.md`
  - `docs/MCP_SETUP.md`
  - `opencode.jsonc`
  - `.mcp.json`
  - `.gitignore`
  - `AGENTS.md`
  - `README.md`
- Verification:
  - File structure, references, and git status verify kora hobe.

### 2026-12-01 - Rename project folder and git remote
- Type: Plan/Change
- Status: Done
- Summary:
  - Local folder rename: `/home/pr0xy/deploy-v4-Done` -> `/home/pr0xy/RADIUS_Universal`.
  - Git remote `origin` URL update: `https://github.com/mahamudulhasaankhan/RADIUS_Universal.git`.
  - Documentation example paths update kora hoyeche.
- Files:
  - `README.md`
  - `docs/MCP_SETUP.md`
  - `docs/CHANGELOG.md`
  - Git local config (`origin` remote URL)
- Verification:
  - `git remote -v`, folder existence, and `deploy-v4-Done` reference check.

### 2026-12-01 - Add git-auto-commit skill
- Type: Plan/Change
- Status: Done
- Summary:
  - `.agents/skills/git-auto-commit/SKILL.md` add kora hoyeche: প্রতিটা approved task শেষে শুধু ওই task-এর ফাইল commit করে current branch-এ push kore.
  - `AGENTS.md`-e rule add kora hoyeche jate workflow-er Phase 4 er por ei skill automatically follow hoy.
  - Safety: `git add -A` nishiddho, unrelated/uncommitted user changes untouched, force push/rebase/amend nishiddho.
- Files:
  - `.agents/skills/git-auto-commit/SKILL.md`
  - `AGENTS.md`
  - `docs/PATTERNS.md`
  - `docs/CHANGELOG.md`
- Verification:
  - Skill frontmatter valid (`name` = folder name) ebong AGENTS.md reference check kora hoyeche.

### 2026-12-01 - Security hardening + ops baseline
- Type: Plan/Change
- Status: Done (code), rotation/TLS/firewall pending user run
- Summary:
  - `settings.py` env-driven kora hoyeche; committed `SECRET_KEY`/DB password remove; `.env.example` add.
  - `deploy.sh`: hardcoded MySQL root pass remove (env > cred file > random), FreeRADIUS config dir auto-detect (3.0/3.2), `read_clients = yes`, `.env` generation (640), gunicorn `www-data` + `EnvironmentFile`, backup cron.
  - `freeradius/mods-available/sql`: real password placeholder + `read_clients = yes`; `mods-enabled/sql` absolute symlink → relative.
  - Admin: password field masked (`PasswordInput`), new-user password required; username rename cascade child tables.
  - `/healthz/` endpoint, smoke tests, pinned Django, CI workflow.
  - `deploy/backup.sh`, `deploy/rotate-secrets.sh`, `deploy/harden.sh`, `deploy/apply-live.sh`, `docs/SECURITY.md`, `docs/ROADMAP.md`.
- Files:
  - `app/radius_manager/settings.py`, `app/radius_auth/{admin,models,views,tests}.py`, `app/radius_manager/urls.py`
  - `app/requirements.txt`, `app/.env.example`
  - `deploy.sh`, `freeradius/mods-available/sql`, `freeradius/mods-enabled/sql`
  - `deploy/{backup,rotate-secrets,harden}.sh`
  - `.github/workflows/ci.yml`, `README.md`, `docs/*`
- Verification:
  - `bash -n deploy.sh` + deploy scripts pass; leftover secret/absolute-path grep clean.
  - Django test suite (`manage.py test`) CI-te cholbe; local venv-e run kora hoyeche.


