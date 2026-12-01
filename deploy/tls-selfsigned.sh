#!/usr/bin/env bash
# Create/refresh a local self-signed certificate for nginx HTTPS.
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo 'run with sudo/root' >&2; exit 1; }
CERT_DIR=/etc/ssl/radius-manager
install -d -o root -g www-data -m 0750 "$CERT_DIR"
NAME="${TLS_COMMON_NAME:-$(hostname -f 2>/dev/null || hostname)}"
openssl req -x509 -nodes -days 825 -newkey rsa:3072 \
  -keyout "$CERT_DIR/key.pem" -out "$CERT_DIR/cert.pem" \
  -subj "/CN=${NAME}" >/dev/null 2>&1
chown root:www-data "$CERT_DIR/key.pem" "$CERT_DIR/cert.pem"
chmod 0640 "$CERT_DIR/key.pem"
chmod 0644 "$CERT_DIR/cert.pem"
nginx -t
systemctl reload nginx
curl -kfsS https://127.0.0.1/healthz >/dev/null
echo 'nginx self-signed TLS certificate renewed. Replace with trusted cert for production.'
