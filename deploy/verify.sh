#!/usr/bin/env bash
# Check prod after a deploy (deploy.sh runs it; it also runs alone):
#   deploy/verify.sh [expected-revision] [app-dir]
# Checks the deployed revision, /healthz through Caddy, and that the bot's
# menu button and webhook point at prod. A local run with the prod token can
# repoint the menu button; curl on the server does not show that.
# Bot API reads can lag ~1 min after a write, so those checks retry.
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
expected="${1:-$(git rev-parse HEAD)}"
app_dir="${2:-/opt/german_test_bot}"

ssh "$DEPLOY_HOST" bash -s -- "$expected" "$app_dir" <<'REMOTE'
set -uo pipefail
cd "$2"
# Last value of KEY in .env, without surrounding quotes.
env_get() { sed -n "s/^$1=//p" .env | tail -1 | sed -E "s/^([\"'])(.*)\1$/\2/"; }
host="$(env_get PUBLIC_HOST)"
failed=0

# Prints a URL field of a Bot API GET result. Python reads the token from
# the environment, so it never shows in a process list.
bot_api_url() {
  BOT_TOKEN="$(env_get BOT_TOKEN)" python3 - "$1" "$2" <<'PY'
import json, os, sys, urllib.request
method, field = sys.argv[1], sys.argv[2]
url = f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/{method}"
result = json.load(urllib.request.urlopen(url, timeout=10))["result"]
for key in field.split("."):
    result = result[key]
print(result)
PY
}

# check <name> <expected> <tries> <command...>
check() {
  local name="$1" want="$2" tries="$3" got=""
  shift 3
  for i in $(seq 1 "$tries"); do
    got="$("$@" 2>/dev/null || true)"
    # Telegram adds a trailing slash to URLs.
    [ "${got%/}" = "${want%/}" ] && { echo "ok    $name"; return; }
    [ "$i" -lt "$tries" ] && sleep 10
  done
  echo "FAIL  $name: want '$want', got '$got'"
  failed=1
}

check revision "$1" 1 cat REVISION
check healthz 200 6 curl -s -o /dev/null -w '%{http_code}' "https://$host:8443/healthz"
check "menu button" "$(env_get WEBAPP_URL)" 12 bot_api_url getChatMenuButton web_app.url
check webhook "$(env_get WEBHOOK_URL)" 12 bot_api_url getWebhookInfo url
exit $failed
REMOTE
