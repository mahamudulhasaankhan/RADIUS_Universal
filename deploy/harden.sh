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
RADIUS_CIDRS="${RADIUS_CIDRS:-}"

if [[ "${1:-}" != "--yes" ]]; then
  echo "This will enable UFW (default deny incoming) and fail2ban."
  echo "SSH port: $SSH_PORT | HTTPS portal: 443/tcp | RADIUS allowed CIDRs: ${RADIUS_CIDRS:-none (RADIUS will be blocked)}"
  read -r -p "Continue? [y/N] " reply
  [[ "${reply,,}" == "y" ]] || { echo "aborted"; exit 1; }
fi

apt-get install -y ufw fail2ban

ufw default deny incoming
ufw default allow outgoing
ufw allow "${SSH_PORT}/tcp" comment 'ssh'
ufw allow 80/tcp comment 'http redirect'
ufw allow 443/tcp comment 'https portal'
if [[ -n "$RADIUS_CIDRS" ]]; then
  IFS=',' read -r -a CIDRS <<< "$RADIUS_CIDRS"
  for cidr in "${CIDRS[@]}"; do
    cidr="${cidr//[[:space:]]/}"
    [[ -n "$cidr" ]] || continue
    ufw allow from "$cidr" to any port 1812 proto udp comment 'RADIUS authentication'
    ufw allow from "$cidr" to any port 1813 proto udp comment 'RADIUS accounting'
  done
else
  echo "WARNING: RADIUS UDP ports remain blocked; set RADIUS_CIDRS to the trusted NAS source ranges and rerun."
fi

ufw --force enable
ufw status verbose

systemctl enable fail2ban
systemctl restart fail2ban
fail2ban-client status || true

echo "Done. If you use a non-default SSH port, re-run with SSH_PORT=<port>."
