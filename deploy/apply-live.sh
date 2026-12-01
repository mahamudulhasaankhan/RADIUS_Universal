#!/bin/bash
# One-shot live apply in the safe order:
#   1. pre-deploy backup (DB + FreeRADIUS/Apache/systemd config)
#   2. deploy.sh (env-driven config, FreeRADIUS 3.2, www-data gunicorn)
#   3. rotate-secrets.sh (new SECRET_KEY + MySQL app password)
#   4. harden.sh (UFW + fail2ban, optional)
#
# Usage:
#   sudo bash deploy/apply-live.sh                 # interactive prompts
#   sudo bash deploy/apply-live.sh --yes           # no prompts (harden on)
#   sudo bash deploy/apply-live.sh --yes --skip-harden
#
# TLS is intentionally NOT automated here — see docs/SECURITY.md.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }

ASSUME_YES=0
DO_HARDEN=1
DO_TLS=0
for arg in "$@"; do
  case "$arg" in
    --yes) ASSUME_YES=1 ;;
    --skip-harden) DO_HARDEN=0 ;;
    --tls) DO_TLS=1 ;;
    *) echo "unknown option: $arg"; exit 1 ;;
  esac
done

confirm() {
  [[ "$ASSUME_YES" -eq 1 ]] && return 0
  local reply
  read -r -p "$1 [y/N] " reply
  [[ "${reply,,}" == "y" ]]
}

CRED_FILE="${CRED_FILE:-/root/deployment_credentials.txt}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${BACKUP_DIR:-/root/radius-predeploy-$STAMP}"

ROOT_PASS=""
if [[ -f "$CRED_FILE" ]]; then
  ROOT_PASS="$(awk -F': *' '/^\[MySQL root\]/{f=1; next} /^\[/{f=0} f && /^password/{print $2; exit}' "$CRED_FILE")"
fi

echo "== 1/4 pre-deploy backup -> $BACKUP_DIR"
install -d -m 700 "$BACKUP_DIR"
if [[ -n "$ROOT_PASS" ]]; then
  MYSQL_PWD="$ROOT_PASS" mysqldump -u root --single-transaction --no-tablespaces --routines --triggers radius \
    | gzip -9 > "$BACKUP_DIR/radius.sql.gz"
else
  mysqldump -u root -p --single-transaction --no-tablespaces --routines --triggers radius \
    | gzip -9 > "$BACKUP_DIR/radius.sql.gz"
fi
tar -czf "$BACKUP_DIR/config.tar.gz" \
  /etc/freeradius \
  /etc/apache2/sites-available/radius.conf \
  /etc/systemd/system/gunicorn.service 2>/dev/null || \
  echo "warning: some config paths missing"
chmod 600 "$BACKUP_DIR"/*.gz
echo "   ✔ backup saved"

echo "== 1.5/4 importing existing clients.conf NAS entries into SQL"
bash "$REPO_DIR/deploy/import-clients.sh" || echo "   ⚠ client import failed — NAS devices may need manual re-add"

confirm "Apply deploy.sh now? Services restart korbe (few seconds downtime)." || exit 1
echo "== 2/4 deploy"
bash "$REPO_DIR/deploy.sh"

confirm "Rotate SECRET_KEY + MySQL app password now?" || exit 0
echo "== 3/4 rotate secrets"
ROTATE_ARGS=()
[[ "$ASSUME_YES" -eq 1 ]] && ROTATE_ARGS+=(--yes)
MYSQL_ROOT_PASS="$ROOT_PASS" bash "$REPO_DIR/deploy/rotate-secrets.sh" "${ROTATE_ARGS[@]}"

if [[ "$DO_TLS" -eq 1 ]]; then
  if confirm "Enable self-signed HTTPS on :443 now? (gunicorn -> 127.0.0.1)"; then
    echo "== TLS"
    bash "$REPO_DIR/deploy/tls-selfsigned.sh"
  else
    echo "   skipped TLS"
  fi
fi

if [[ "$DO_HARDEN" -eq 1 ]]; then
  if confirm "Enable UFW + fail2ban now? (SSH port 22 dhora hoy)"; then
    echo "== 4/4 harden"
    HARDEN_ARGS=()
    [[ "$ASSUME_YES" -eq 1 ]] && HARDEN_ARGS+=(--yes)
    bash "$REPO_DIR/deploy/harden.sh" "${HARDEN_ARGS[@]}"
  else
    echo "   skipped hardening"
  fi
fi

echo
echo "== final health check"
if curl -fsS http://127.0.0.1:8000/healthz; then
  echo
  echo "✔ live apply complete"
else
  echo "⚠ /healthz failed — journalctl -u gunicorn -n 50"
  exit 1
fi
