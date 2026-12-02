# Decisions (ADR-lite)

Project-er important decisions, karon, ebong impact ei file-e record thakbe.

## Format

```md
### YYYY-MM-DD - Decision title
- Status: Proposed | Accepted | Superseded
- Context:
  - ...
- Decision:
  - ...
- Why:
  - ...
- Consequences:
  - ...
```

## Decisions

### 2026-12-01 - Use a custom Jinja2 UI for the primary portal
- Status: Accepted
- Context:
  - Generic SQLAdmin pages did not preserve the old Jazzmin/Django portal layout or its grouped workflows.
- Decision:
  - The primary and only management interface is a custom FastAPI/Jinja2 UI with the prior section structure; SQLAdmin has been removed.
  - Data-changing forms use CSRF protection and synchronize user credentials with FreeRADIUS. Accounting and live-session views remain read-only.
- Why:
  - It gives the user a visible, reviewable replacement before enabling state-changing forms.
- Consequences:
  - Custom auth, CSRF, read-only data views, styles, and tests are maintained by the project.

### 2026-12-02 - Keep RADIUS auth state in sync with managed users
- Status: Accepted
- Context:
  - Managed users live in `radusers`, but FreeRADIUS authenticates from `radcheck`; writes that touched only `radusers` left authentication broken or stale.
  - Disabling or deleting an account must not leave usable credentials behind, while accounting history must be preserved.
- Decision:
  - Every managed user password is stored as an NT hash and mirrored to `radcheck` (`NT-Password`, `:=`) on create/password change.
  - Renames move `radcheck`, `radreply`, `radusergroup`, `naspermission`, and `callingstationid` rows; deletes remove those rows but never touch `radacct`.
  - FreeRADIUS rejects disabled managed users in the SQL check query, with an additional site-policy reject as defense in depth.
  - Stale-session cleanup and credential backfill run through `app.maintenance`, independent of Django.
- Why:
  - Authentication and management must never disagree, and audit/accounting data must survive account removal.
- Consequences:
  - All future user write paths must call the shared `app.services.users` functions instead of editing `radusers` directly.
  - Any new FreeRADIUS deployment must include the inactive-user SQL filter and site-policy block.

### 2026-12-01 - FastAPI-only management runtime
- Status: Accepted
- Context:
  - Django/Gunicorn was replaced after the user requested a full move to FastAPI; PostgreSQL is now the shared data store with FreeRADIUS.
- Decision:
  - FastAPI + custom Jinja2 + Uvicorn is the sole supported management runtime. Django and SQLAdmin source/runtime dependencies are removed from the active deployment.
  - Existing Django-era PostgreSQL tables are retained for data preservation, but are no longer read by the application.
  - FreeRADIUS-owned SQL schema stays under package/config control; Alembic manages only application tables and the `nas.device_group` extension.
- Why:
  - One application/runtime path reduces maintenance and deployment complexity while keeping FreeRADIUS as the RADIUS engine.
- Consequences:
  - Admin/API endpoints must remain authenticated; migration parity must be verified before removing any retained data.

### 2026-12-01 - Use `docs/` as structured project memory
- Status: Accepted
- Context:
  - AI/agent-ra ager changes, decisions, patterns easily khuje pabe na jodi project-e structured memory na thake.
- Decision:
  - `docs/` folder use kora hobe ebong `CHANGELOG.md`, `DECISIONS.md`, `PATTERNS.md`, `MCP_SETUP.md` rakha hobe.
- Why:
  - Markdown files repo-er vitore thake, portable, human+AI readable.
- Consequences:
  - Agents/docs update discipline maintain korte hobe.

### 2026-12-01 - Migrate `.agents/project-log/WORKLOG.md` to `docs/CHANGELOG.md`
- Status: Accepted
- Context:
  - Worklog already chilo `.agents/project-log/WORKLOG.md`-e; user chaisilo existing memory docs-e shift korte.
- Decision:
  - Existing worklog entries `docs/CHANGELOG.md`-e migrate kora hoyeche; old worklog folder remove kora hobe.
- Why:
  - Ekta canonical change-history location thakle confusion kom hoy.
- Consequences:
  - Purono path reference update korte hobe.

### 2026-12-01 - Universal workflow instructions via `AGENTS.md` + `.agents/skills`
- Status: Accepted
- Context:
  - User universal setup chaisilo, tool-specific duplicate files na.
- Decision:
  - `AGENTS.md` and `.agents/skills/project-workflow/SKILL.md` canonical thakbe.
- Why:
  - Common convention, repo-portable, low duplication.
- Consequences:
  - Kichu tool-specific auto-discovery miss korte pare; `docs/MCP_SETUP.md`-e setup guidance thakbe.

### 2026-12-01 - Provide common MCP config files with safe defaults
- Status: Accepted
- Context:
  - User chaisilo sob AI-er jonno MCP setup kora; all clients same config format use kore na.
- Decision:
  - `opencode.jsonc`, `.mcp.json`, ebong `docs/MCP_SETUP.md` deya hobe; no secrets.
- Why:
  - Practical baseline + documentation beshi portable.
- Consequences:
  - User-er local client onujayi config adapt/enable korte hote pare.

### 2026-12-01 - Env-driven Django config (no secrets in repo)
- Status: Accepted
- Context:
  - Public repo-te `SECRET_KEY`, MySQL app password, fixed root password commit hoyeche.
- Decision:
  - `settings.py` shudhu `os.environ` pore; real value `.env` (640, root:www-data)-e thake, `deploy.sh` seta generate kore.
- Why:
  - Code/commit-e secret thakle rotation possible na, leak permanent hoy.
- Consequences:
  - Purono deployed value rotate korte hobe (`deploy/rotate-secrets.sh`); `.env` chara local run SQLite fallback-e cholbe.

### 2026-12-01 - FreeRADIUS clients read from SQL (`read_clients = yes`)
- Status: Accepted
- Context:
  - Django `Nas` model chilo, kintu FreeRADIUS `sql` module-e `read_clients = no` — NAS management effectively non-functional.
- Decision:
  - `read_clients = yes`; `nas` table source of truth.
- Why:
  - Ekta hi UI theke NAS + secret manage kora jay.
- Consequences:
  - NAS add/edit er por `systemctl restart freeradius` dorkar; bhul secret hole auth fail korbe.

### 2026-12-01 - FreeRADIUS version dir auto-detect, relative symlinks
- Status: Accepted
- Context:
  - Live host-e FreeRADIUS 3.2.8, kintu deploy.sh hardcoded `/etc/freeradius/3.0`; repo-e absolute symlink chilo.
- Decision:
  - `FR_CONF_DIR` detect (`/etc/freeradius/[0-9]*` latest), symlink relative.
- Why:
  - 3.0 EOL; distro upgrade-e installer bhenge jeto.
- Consequences:
  - Deploy script-e version-specific assumption nei.

### 2026-12-01 - TLS/firewall deploy script-e na, runbook-e
- Status: Proposed
- Context:
  - Server LAN-only (10.10.10.x), domain/TLS decision user-er kache.
- Decision:
  - `deploy/harden.sh` (UFW+fail2ban) ebong `docs/SECURITY.md` runbook deya hobe; TLS setup deploy flow-er baire.
- Why:
  - Bhul firewall/TLS change-e SSH lockout ba portal downtime risk.
- Consequences:
  - User ke explicit `sudo bash deploy/harden.sh --yes` chalate hobe.

