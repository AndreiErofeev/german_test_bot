#!/usr/bin/env bash
# One-time VPS setup (issue #2); safe to re-run. Run as root on the server:
#   ssh <host> 'bash -s -- <public-host>' < deploy/setup-server.sh
# Installs Docker Engine from Docker's apt repo, creates /opt/german_test_bot
# with a prod .env holding generated secrets (never overwritten), and installs
# the nightly backup cron. BOT_TOKEN is left empty: add it to the .env by hand.
set -euo pipefail
PUBLIC_HOST="${1:?usage: setup-server.sh <public-host>}"
APP_DIR=/opt/german_test_bot

if ! command -v docker >/dev/null; then
  apt-get update
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

command -v rsync >/dev/null || apt-get install -y rsync

mkdir -p "$APP_DIR"
chmod 700 "$APP_DIR"
if [ ! -f "$APP_DIR/.env" ]; then
  (
    umask 077
    cat > "$APP_DIR/.env" <<ENV
ENV=prod
BOT_TOKEN=
PUBLIC_HOST=$PUBLIC_HOST
WEBAPP_URL=https://$PUBLIC_HOST:8443
WEBHOOK_URL=https://$PUBLIC_HOST:8443/tg/webhook
WEBHOOK_SECRET=$(openssl rand -hex 32)
POSTGRES_USER=app
POSTGRES_PASSWORD=$(openssl rand -hex 24)
POSTGRES_DB=german_test_bot
FEEDBACK_CHAT_ID=
ADMIN_USER_ID=
ENV
  )
fi

cat > /etc/cron.d/german_test_bot-backup <<CRON
30 3 * * * root $APP_DIR/deploy/backup.sh >> /var/log/german_test_bot-backup.log 2>&1
CRON
echo "setup done; BOT_TOKEN set: $(grep -q '^BOT_TOKEN=.' "$APP_DIR/.env" && echo yes || echo no)"
