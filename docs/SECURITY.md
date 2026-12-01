# Security Guide

Ei file-e RADIUS Manager-er security posture, secret rotation, git-history
purge, TLS, firewall ebong FreeRADIUS hardening steps ache.

> **Status note:** ei repository public chilo ebong purono commit-e live
> credential (Django `SECRET_KEY`, MySQL password, fixed root password)
> chilo. Code theke secret remove kora hoyeche, kintu **purono value gulo
> compromised dhore nite hobe** — rotate na kore history purge korle labh nei.

## 1) Secret rotation (first priority)

Server-e root hisebe:

```bash
sudo bash deploy/rotate-secrets.sh
```

Ei script:

- notun 50-char `DJANGO_SECRET_KEY` + 24-char MySQL app password generate kore
- MySQL user, `/opt/radius_manager/.env`, FreeRADIUS `mods-available/sql`,
  `/root/deployment_credentials.txt` update kore
- `gunicorn` + `freeradius` restart kore, `/healthz` check kore

MySQL **root** password jodi purono hardcoded value hoy, manually rotate korun:

```bash
sudo mysql
ALTER USER 'root'@'localhost' IDENTIFIED BY '<new-strong-password>';
FLUSH PRIVILEGES;
```

Tarpor `/root/deployment_credentials.txt`-e notun value likhun (root-only, `chmod 600`)।
`deploy.sh` rerun korle cred file theke root password reuse kore.

### FreeRADIUS NAS secret

Django admin → **Device List** → প্রতিটা NAS-er `secret` field notun random
value diye save korun, tarpor NAS device-e same secret configure korun.
`clients.conf`-e `testing123` (default) kokhono production-e rakhaben na.

## 2) Git history purge (destructive — explicit permission lagbe)

Rotation-er por:

```bash
git clone --mirror https://github.com/mahamudulhasaankhan/RADIUS_Universal.git
cd RADIUS_Universal.git
# Replace leaked values (regex) — actual values kokhono commit korben na
git filter-repo --replace-text ../redactions.txt
git push --force --all
git push --force --tags
```

`redactions.txt` e line format: `literal:<leaked-value>==>REDACTED`.

Sokt warning:

- force-push destructive; team-er sob clone re-clone korte hobe
- GitHub-e purono object cache thakte pare; sensitive data hole GitHub Support
  er through'e removal request din
- jodi repo public-i thake, dhore nin secret already copied — **rotation-i main fix**

## 3) TLS / reverse proxy

`gunicorn` default `0.0.0.0:8000` (HTTP). Production-e ekta reverse proxy diye
HTTPS terminate korun ebong gunicorn-ke localhost-e bound korun:

```bash
# /opt/radius_manager/.env
DJANGO_ALLOWED_HOSTS=radius.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://radius.example.com
DJANGO_BEHIND_TLS_PROXY=1
```

```bash
# /etc/systemd/system/gunicorn.service
ExecStart=... --bind 127.0.0.1:8000 ...
# deploy.sh: GUNICORN_BIND=127.0.0.1:8000 sudo -E bash ./deploy.sh
```

Options:

- **Public domain:** Caddy/Nginx + Let's Encrypt
- **LAN-only:** internal CA ba self-signed certificate
- **No TLS now:** অন্তত firewall diye LAN-e restrict korun

## 4) Firewall / fail2ban

```bash
sudo bash deploy/harden.sh --yes
```

Script UFW enable kore: SSH (22) + HTTP (80) open, portal port (8000) shudhu
RFC1918 LAN range theke allow, fail2ban install kore.

> SSH non-default port hole `SSH_PORT=<port>` din, nahole lockout risk.

## 5) File permissions

- `/opt/radius_manager/.env` — `640 root:www-data`
- `/opt/radius_manager/radius_manager/settings.py` — code-e secret nei
- gunicorn `www-data` hisebe chole (root na)
- `/root/deployment_credentials.txt` — `600 root:root`

## 6) FreeRADIUS

- `mods-available/sql`-e `read_clients = yes` — NAS list Django `nas` table theke
  ashe; NAS add/edit korle FreeRADIUS restart lagbe (`systemctl restart freeradius`)
- Age theke `clients.conf`-e NAS thakle deploy-er age import korun:
  `sudo bash deploy/import-clients.sh` (CIDR/range block support kore na —
  single IP-e vag korte hobe)
- FreeRADIUS **3.2.x** (3.0 EOL); repo symlink relative, deploy.sh version
  directory auto-detect kore
- `security.require_message_authenticator` default `auto` rakhen (BlastRADIUS)

## 7) Health check

```bash
curl -fsS http://127.0.0.1:8000/healthz
```

Response: `{"status":"ok","checks":{"database":"ok"}}`
