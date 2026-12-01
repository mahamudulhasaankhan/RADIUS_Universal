# Roadmap

Priority-wise backlog. Status: `Done` | `In progress` | `Planned`.

## P0 — Security (must)

- [x] Secrets repo theke remove (env-driven settings, `.env`, no hardcoded root pass)
- [x] FreeRADIUS config path auto-detect (3.0/3.2) + relative symlinks
- [x] Admin password field masked + NT-hash logic preserved
- [ ] Live secret rotation (`deploy/rotate-secrets.sh`) — user run korbe
- [ ] Git history purge + force-push — explicit permission lagbe
- [ ] TLS termination (domain/internal CA) + gunicorn localhost bind
- [ ] Firewall + fail2ban (`deploy/harden.sh`)

## P1 — Functional

- [x] `read_clients = yes` (Django NAS list FreeRADIUS-e apply hoy)
- [x] Username rename cascade (permission/calling-station rows sync)
- [x] `/healthz` endpoint + smoke tests
- [ ] CoA / Disconnect button for online sessions
- [ ] User self-service portal (password change, session history)
- [ ] Bulk import/export CSV (users, NAS, permissions)
- [ ] Reports: top users by traffic/time, monthly usage, CSV export
- [ ] Alerts (failed-auth spike, NAS down) via email/Telegram

## P2 — Quality / Ops

- [x] CI workflow (`manage.py check` + tests on push/PR)
- [x] Automated backup script + cron (`deploy/backup.sh`)
- [x] Requirements pinned for Django + whitenoise added
- [ ] Full dependency lock (`pip freeze > app/requirements.lock`)
- [ ] Restore drill documentation + verification
- [ ] Structured logging + log rotation for gunicorn
- [ ] Deploy template refactor (sed injection replace kora)

## P3 — Product ideas

- [ ] REST API + Mikrotik router sync
- [ ] Multi-tenant / multi-branch support
- [ ] Voucher / guest access, bandwidth quota, time-based packages
- [ ] Admin MFA (TOTP) + full audit trail
