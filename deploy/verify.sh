#!/usr/bin/env bash
# Check prod after a deploy (deploy.sh runs it; it also runs alone):
#   deploy/verify.sh [expected-revision]
# Checks the deployed revision, /healthz through Caddy, and that the bot's
# menu button and webhook point at prod. A local run with the prod token can
# repoint the menu button; curl on the server does not show that.
# Bot API reads can lag ~1 min after a write, so each check retries.
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
expected="${1:-$(git rev-parse HEAD)}"

ssh "$DEPLOY_HOST" bash -s -- "$expected" <<'REMOTE'
set -uo pipefail
cd /opt/german_test_bot
env_get() { sed -n "s/^$1=//p" .env | tail -1; }
token="$(env_get BOT_TOKEN)"
host="$(env_get PUBLIC_HOST)"
webapp_url="$(env_get WEBAPP_URL)"
webhook_url="$(env_get WEBHOOK_URL)"
api="https://api.telegram.org/bot$token"
failed=0

# check <name> <expected> <command printing the actual value>
check() {
  local name="$1" want="$2" got=""
  for _ in $(seq 1 12); do
    got="$(eval "$3" 2>/dev/null || true)"
    # Telegram adds a trailing slash to URLs.
    [ "${got%/}" = "${want%/}" ] && { echo "ok    $name"; return; }
    sleep 10
  done
  echo "FAIL  $name: want '$want', got '$got'"
  failed=1
}

check revision "$1" "cat REVISION"
check healthz 200 "curl -s -o /dev/null -w '%{http_code}' https://$host:8443/healthz"
check "menu button" "$webapp_url" \
  "curl -s $api/getChatMenuButton | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"result\"][\"web_app\"][\"url\"])'"
check webhook "$webhook_url" \
  "curl -s $api/getWebhookInfo | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"result\"][\"url\"])'"
exit $failed
REMOTE
