#!/usr/bin/env bash
# Local dev inside real Telegram. The dev bot (BOT_DEV_TOKEN in the local
# .env, never the prod bot) polls from this machine; the Mini App is served
# by Vite through a Cloudflare quick tunnel, because Telegram only opens
# HTTPS Mini Apps. At startup the app points the dev bot's menu button at
# the tunnel URL. Usage: scripts/dev-telegram.sh (Ctrl-C stops everything).
set -euo pipefail
cd "$(dirname "$0")/.."

BOT_DEV_TOKEN="$(sed -n 's/^BOT_DEV_TOKEN=//p' .env)"
: "${BOT_DEV_TOKEN:?set BOT_DEV_TOKEN in .env (a dev bot from @BotFather)}"
command -v cloudflared >/dev/null || { echo "install cloudflared: brew install cloudflared"; exit 1; }

log_dir="$(mktemp -d)"
pids=()
cleanup() {
  [ ${#pids[@]} -gt 0 ] && kill "${pids[@]}" 2>/dev/null
  rm -rf "$log_dir"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

docker compose up -d db >/dev/null
.venv/bin/python -m alembic upgrade head

# Quick tunnels sometimes fail to start: try up to 3 times. The pattern needs
# a hyphen so it skips api.trycloudflare.com in error messages.
url=""
for attempt in 1 2 3; do
  cloudflared tunnel --no-autoupdate --url http://localhost:5173 >"$log_dir/tunnel.log" 2>&1 &
  tunnel_pid=$!
  for _ in $(seq 30); do
    url="$(grep -oE 'https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com' "$log_dir/tunnel.log" | head -1 || true)"
    [ -n "$url" ] && break
    sleep 1
  done
  [ -n "$url" ] && break
  kill "$tunnel_pid" 2>/dev/null || true
  echo "tunnel attempt $attempt failed"
done
[ -n "$url" ] || { cat "$log_dir/tunnel.log"; exit 1; }
pids+=("$tunnel_pid")

# Own API port, so a plain dev server on :8000 can keep running.
api_port=8020
(cd webapp && VITE_E2E_API_TARGET="http://127.0.0.1:$api_port" exec node_modules/.bin/vite --strictPort) &
pids+=($!)
BOT_TOKEN="$BOT_DEV_TOKEN" WEBAPP_URL="$url" ENV=dev \
  .venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port "$api_port" &
pids+=($!)

echo "Mini App: $url"
echo "Open the dev bot in Telegram and tap its menu button. Ctrl-C stops everything."
wait
