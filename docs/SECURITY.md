# Security and Operations

## Secrets
- Live secrets live in `/opt/radius_manager/.env` (root:www-data, mode 640) and `/root/deployment_credentials.txt` (root-only, mode 600).
- Never commit `.env`, passwords, admin credentials, PostgreSQL DSNs with passwords, or NAS shared secrets.
- Rotate the PostgreSQL app password and FastAPI admin password with `sudo bash deploy/rotate-secrets.sh`; it restarts FastAPI and FreeRADIUS and verifies health.
- Treat backups as secret-bearing files; they are root-only under `/var/backups/radius-manager`.

## Network exposure
- Keep PostgreSQL bound to localhost/private network; do not expose TCP 5432 publicly.
- RADIUS uses UDP 1812 (authentication) and UDP 1813 (accounting). Allow only the actual NAS/client source addresses where possible.
- Admin/API traffic should use HTTPS only. `deploy.sh` creates a self-signed certificate for initial setup; replace it with a trusted certificate before public production use.
- Firewall policy is not automatically changed by the installer to avoid SSH lockout. Review `deploy/harden.sh` and your network before applying rules.

## Application controls
- The custom Jinja2 UI requires a secure admin session; `/api/*` requires HTTP Basic credentials. The temporary SQLAdmin fallback at `/sqladmin` has its own authenticated session.
- Health endpoint `/healthz` is public and intentionally reveals only service/database status.
- `SiteSettings.allowed_ips` supports an optional comma-separated IP/CIDR allowlist. Keep it empty only when network controls provide equivalent protection.
- NAS shared secrets and password hashes must not be included in list/report API responses or logs.

## FreeRADIUS
- FreeRADIUS remains the authentication protocol engine; FastAPI never handles RADIUS packets.
- Use long random shared secrets per NAS. Confirm Message-Authenticator support before enforcing `require_message_authenticator = yes` globally.
- Review TLS certificates and EAP policy before enabling EAP-TLS/PEAP for production users.

## Backups and recovery
- Daily PostgreSQL/config backups are written to `/var/backups/radius-manager` and retained for 14 days.
- Run a restore drill in a separate database before relying on backups.
- Django-era tables are retained after the runtime migration; do not drop them until their contents and retention needs are reviewed.
