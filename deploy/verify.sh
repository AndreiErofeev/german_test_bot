#!/usr/bin/env bash
# Check prod after a deploy (deploy.sh and rollback.sh run it; it also runs
# alone):
#   deploy/verify.sh [expected-revision] [app-dir]
# Checks the deployed revision on disk and in the running app (/version),
# /healthz through Caddy, the Mini App cache headers, and that the bot's menu
# button and webhook point at prod (never a tunnel). A local run with the prod
# token can repoint the menu button; curl on the server does not show that.
# Bot API reads can lag ~1 min after a write, so those checks retry.
# Exit 0 = every check passed. On success it prints the Mini App URL.
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
expected="$(git rev-parse --verify "${1:-HEAD}^{commit}")"
app_dir="${2:-/opt/german_test_bot}"
# Builds older than the /version route cannot report it (a rollback target).
has_version=0
git show "$expected:backend/api/routes/health.py" 2>/dev/null | grep -q '"/version"' && has_version=1

ssh "$DEPLOY_HOST" bash -s -- "$expected" "$app_dir" "$has_version" <<'REMOTE'
set -uo pipefail
cd "$2"
# Last value of KEY in .env, without surrounding quotes.
env_get() { sed -n "s/^$1=//p" .env | tail -1 | sed -E "s/^([\"'])(.*)\1$/\2/"; }
host="$(env_get PUBLIC_HOST)"
base="https://$host:8443"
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

# /version answers only private peers: connect over loopback, not the
# public address (that peer is public and gets a 404).
running_revision() {
  curl -sf --resolve "$host:8443:127.0.0.1" "$base/version" \
    | python3 -c 'import json, sys; print(json.load(sys.stdin)["revision"])'
}

# Cache-Control of a URL, as sent.
cache_control() {
  curl -sfI "$1" | tr -d '\r' | sed -n 's/^[Cc]ache-[Cc]ontrol: *//p' | tail -1
}

# Cache-Control of the first hashed asset that index.html loads.
asset_cache_control() {
  local asset
  asset="$(curl -sf "$base/" | grep -oE '/assets/[^"]+' | head -1)"
  [ -n "$asset" ] && cache_control "$base$asset"
}

# Prints the menu button URL if its host is PUBLIC_HOST and not a tunnel.
menu_button_host() {
  bot_api_url getChatMenuButton web_app.url | python3 -c '
import re, sys
from urllib.parse import urlsplit
url, host = sys.stdin.read().strip(), sys.argv[1]
tunnel = r"(trycloudflare\.com|ngrok|loca\.lt|localhost\.run|serveo|pinggy|devtunnels\.ms|localhost|127\.0\.0\.1)"
name = urlsplit(url).hostname or ""
print(host if name == host and not re.search(tunnel, name) else f"{url} (not prod)")
' "$host"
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
check healthz 200 6 curl -s -o /dev/null -w '%{http_code}' "$base/healthz"
if [ "$3" = 1 ]; then
  check "running revision" "$1" 6 running_revision
else
  echo "skip  running revision: this build has no /version route"
fi
check "index.html cache" "no-cache" 1 cache_control "$base/"
check "asset cache" "public, max-age=31536000, immutable" 1 asset_cache_control
check "menu button" "$(env_get WEBAPP_URL)" 12 bot_api_url getChatMenuButton web_app.url
check "menu button host" "$host" 1 menu_button_host
check webhook "$(env_get WEBHOOK_URL)" 12 bot_api_url getWebhookInfo url
[ "$failed" = 0 ] && echo "miniapp_url=$(env_get WEBAPP_URL)"
exit $failed
REMOTE
