# Roadmap

## P0 — Security and deployment
- [x] PostgreSQL runtime for FreeRADIUS + FastAPI
- [x] HTTPS nginx reverse proxy and root-only credentials
- [x] FastAPI admin/API authentication
- [x] DB/config backup script and rotation tooling
- [ ] Replace self-signed TLS certificate with trusted domain/internal CA certificate
- [ ] Configure/review host firewall and fail2ban for actual deployment topology
- [ ] Restore drill from a recent PostgreSQL backup
- [ ] Confirm BlastRADIUS `require_message_authenticator` compatibility for each NAS

## P1 — Product parity
- [x] Custom Jinja2 UI CRUD for users, NAS, groups, permissions, Calling Station IDs, settings, and permission profiles
- [x] RADIUS NT-Password synchronization, inactive-account rejection, and user lifecycle cleanup
- [x] Remove SQLAdmin runtime/dependency; retain read-only accounting/session views
- [x] Health endpoint and top-users report endpoint
- [x] NT-hash helper and protected credential verification endpoint
- [ ] CoA / Disconnect session action
- [ ] CSV import/export and bulk user/NAS operations
- [ ] Usage reports and per-user history
- [ ] Admin MFA and audit trail

## P2 — Reliability and performance
- [x] Alembic baseline migration; FreeRADIUS schema kept package-owned
- [ ] Query/index review using real production query plans
- [ ] Accounting retention/partitioning policy based on business/legal needs
- [ ] Structured logs, log rotation, and metrics/alerts
- [ ] Multi-node PostgreSQL/FreeRADIUS high availability if scale requires it

## P3 — Optional authentication/integrations
- [ ] EAP-TLS rollout with trusted CA and managed client certificates
- [ ] MAC authentication policy and operational workflow
- [ ] LDAP/AD integration or RADIUS proxy/realm routing if required
- [ ] Mikrotik/router sync API
