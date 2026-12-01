#!/bin/bash
# Optional hardening: UFW + fail2ban. Keeps SSH (22/tcp) open.
#
#   sudo bash deploy/harden.sh --yes
#
# WARNING: enabling a firewall can lock you out if SSH is not on port 22.
# Check `ss -tlnp | grep sshd` before running.
set -euo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }

SSH_PORT="${SSH_PORT:-22}"
PORTAL_PORT="${PORTAL_PORT:-8000}"
LAN_CIDRS=(10.0.0.0/8 172.16.0.0/12 192.168.0.0/16)

if [[ "${1:-}" != "--yes" ]]; then
  echo "This will enable UFW (default deny incoming) and fail2ban."
  echo "SSH port: $SSH_PORT | portal port: $PORTAL_PORT (LAN only)"
  read -r -p "Continue? [y/N] " reply
  [[ "${reply,,}" == "y" ]] || { echo "aborted"; exit 1; }
fi

apt-get install -y ufw fail2ban

ufw default deny incoming
ufw default allow outgoing
ufw allow "${SSH_PORT}/tcp" comment 'ssh'
ufw allow 80/tcp comment 'http landing'

for cidr in "${LAN_CIDRS[@]}"; do
  ufw allow from "$cidr" to any port "$PORTAL_PORT" proto tcp comment 'radius portal (LAN)'
done

ufw --force enable
ufw status verbose

systemctl enable fail2ban
systemctl restart fail2ban
fail2ban-client status || true

echo "Done. If you use a non-default SSH port, re-run with SSH_PORT=<port>."
