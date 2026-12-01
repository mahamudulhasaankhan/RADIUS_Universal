#!/bin/bash
# Enable HTTPS with a self-signed certificate (LAN use).
#
#   sudo bash deploy/tls-selfsigned.sh
#
# What it does:
#   1. Creates a self-signed cert with SAN (hostname + every local IP).
#   2. Adds an Apache :443 vhost that reverse-proxies to gunicorn.
#   3. Binds gunicorn to 127.0.0.1:8000 so the plain-HTTP portal is closed.
#   4. Sets DJANGO_BEHIND_TLS_PROXY=1 + https CSRF origin, restarts services.
#
# Browser will show a certificate warning (self-signed). That is expected on
# a LAN; import /etc/ssl/radius-manager/cert.pem into client trust stores to
# remove it.
set -euo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "must run as root"; exit 1; }

PROJECT_ROOT="${PROJECT_ROOT:-/opt/radius_manager}"
ENV_FILE="${ENV_FILE:-$PROJECT_ROOT/.env}"
CERT_DIR="${CERT_DIR:-/etc/ssl/radius-manager}"
DAYS="${DAYS:-825}"

PRIMARY_IP="$(hostname -I | awk '{print $1}')"
HOST_NAME="$(hostname)"

[[ -n "$PRIMARY_IP" ]] || { echo "cannot detect local IP"; exit 1; }
[[ -f "$ENV_FILE" ]] || { echo "missing $ENV_FILE — run deploy.sh first"; exit 1; }

SAN="DNS:${HOST_NAME},DNS:localhost,IP:127.0.0.1,IP:${PRIMARY_IP}"
for ip in $(hostname -I); do
  [[ "$ip" == "$PRIMARY_IP" || "$ip" == "127.0.0.1" ]] && continue
  SAN="${SAN},IP:${ip}"
done

echo "== 1/5 generating self-signed certificate"
install -d -m 750 "$CERT_DIR"
openssl req -x509 -nodes -newkey rsa:4096 -days "$DAYS" \
  -keyout "$CERT_DIR/key.pem" -out "$CERT_DIR/cert.pem" \
  -subj "/CN=${PRIMARY_IP}" \
  -addext "subjectAltName=${SAN}" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
  -addext "extendedKeyUsage=serverAuth" >/dev/null 2>&1
chown root:www-data "$CERT_DIR/key.pem" "$CERT_DIR/cert.pem"
chmod 640 "$CERT_DIR/key.pem"
chmod 644 "$CERT_DIR/cert.pem"
echo "   ✔ $CERT_DIR/cert.pem (SAN: $SAN)"

echo "== 2/5 Apache TLS vhost"
a2enmod ssl proxy proxy_http headers >/dev/null 2>&1
cat >/etc/apache2/sites-available/radius-ssl.conf <<EOF
<VirtualHost *:443>
    ServerName ${PRIMARY_IP}
    SSLEngine on
    SSLCertificateFile /etc/ssl/radius-manager/cert.pem
    SSLCertificateKeyFile /etc/ssl/radius-manager/key.pem

    ProxyPreserveHost On
    ProxyRequests Off
    RequestHeader set X-Forwarded-Proto "https"

    ProxyPass / http://127.0.0.1:8000/
    ProxyPassReverse / http://127.0.0.1:8000/

    ErrorLog  ${APACHE_LOG_DIR:-/var/log/apache2}/radius-ssl-error.log
    CustomLog ${APACHE_LOG_DIR:-/var/log/apache2}/radius-ssl-access.log combined
</VirtualHost>
EOF
a2ensite radius-ssl >/dev/null 2>&1

echo "== 3/5 binding gunicorn to 127.0.0.1:8000"
UNIT=/etc/systemd/system/gunicorn.service
if [[ -f "$UNIT" ]] && grep -q -- '--bind' "$UNIT"; then
  sed -i 's/--bind [^ ]*/--bind 127.0.0.1:8000/' "$UNIT"
  systemctl daemon-reload
else
  echo "   ⚠ $UNIT missing --bind — set --bind 127.0.0.1:8000 manually"
fi

echo "== 4/5 updating Django env for HTTPS"
if grep -q '^DJANGO_BEHIND_TLS_PROXY=' "$ENV_FILE"; then
  sed -i 's/^DJANGO_BEHIND_TLS_PROXY=.*/DJANGO_BEHIND_TLS_PROXY=1/' "$ENV_FILE"
else
  echo 'DJANGO_BEHIND_TLS_PROXY=1' >> "$ENV_FILE"
fi
if grep -q '^DJANGO_CSRF_TRUSTED_ORIGINS=' "$ENV_FILE"; then
  if ! grep -q "https://${PRIMARY_IP}" "$ENV_FILE"; then
    sed -i "s|^DJANGO_CSRF_TRUSTED_ORIGINS=.*|&,https://${PRIMARY_IP}|" "$ENV_FILE"
  fi
else
  echo "DJANGO_CSRF_TRUSTED_ORIGINS=https://${PRIMARY_IP}" >> "$ENV_FILE"
fi
chmod 640 "$ENV_FILE"
chown root:www-data "$ENV_FILE" 2>/dev/null || true

echo "== 5/5 restarting services"
systemctl restart gunicorn
systemctl restart apache2
sleep 2

if curl -kfsS "https://127.0.0.1/healthz" >/dev/null 2>&1; then
  echo "   ✔ HTTPS health check OK"
else
  echo "   ⚠ HTTPS health check failed — check: journalctl -u gunicorn -n 50"
  echo "     tail /var/log/apache2/radius-ssl-error.log"
  exit 1
fi

systemctl is-active --quiet gunicorn && echo "   gunicorn : active"
systemctl is-active --quiet apache2  && echo "   apache2  : active"

echo
echo "Portal: https://${PRIMARY_IP}/admin/  (self-signed — browser warning expected)"
echo "Plain HTTP :8000 is now closed; :443 is the only app entry point."
