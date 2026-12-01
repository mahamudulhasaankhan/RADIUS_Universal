# FreeRADIUS Features — How to enable

Ei doc-ta project-e kon FreeRADIUS feature kivabe enable korte hoy seta describe kore.

## Currently enabled (repo baseline)
- PAP / CHAP / MS-CHAPv2
- EAP: MD5 (default), PEAP (MS-CHAPv2), TTLS, TLS 1.2
- SQL auth + accounting (PostgreSQL)
- Dynamic clients from `nas` table (`read_clients = yes`)
- attr_filter, expiration, logintime, detail logging
- inner-tunnel for EAP

## EAP-TLS (certificate-based auth)
1. CA + server cert generate koro (FreeRADIUS `make certs` ba openssl).
2. Certs copy koro `/etc/freeradius/certs/` (freerad:freerad, 640).
3. `mods-available/eap` er `tls-config tls-common`-e:
   - `certificate_file`, `private_key_file`, `ca_file` set koro.
   - `tls_min_version = "1.2"` (already).
4. Client cert install koro device-e.
5. Test: `eapol_test -c peap.conf -a 127.0.0.1 -p 1812 -s testing123`.

## MAC authentication
1. `mods-enabled/mac` enable koro (symlink).
2. `sites-available/default` authorize section-e `mac` add koro (files/sql er age).
3. Calling-Station-Id allowlist `callingstationid` table-e rakho (already model ache).
4. Policy: `policy.d/mac-auth` (optional) — repo-e commented example deya ache.

## CoA / Disconnect (roadmap)
- `mods-enabled/coa` enable koro.
- `originate-coa` site example follow koro.
- FastAPI admin action/API → trigger CoA packet (not yet implemented).

## rlm_cache (high-volume auth)
- `mods-enabled/cache` + `cache` in authorize.
- TTL short (e.g. 60s) to avoid stale creds.

## rlm_counter (simultaneous-use / quota)
- `mods-enabled/counter` + `radcheck` Simultaneous-Use attribute.

## rlm_rest / rlm_python (external integration)
- `mods-config/python3/radiusd.py` example ache.
- Use for custom auth/accounting logic without C.

## rlm_ldap (AD/LDAP)
- `mods-available/ldap` configure koro, `ldap` in authorize.

## Proxy / Realms
- `proxy.conf` + `realms` configure koro multi-site er jonno.

## Notes
- Config change er por `systemctl restart freeradius`.
- Test always with `radtest` / `eapol_test` before production.