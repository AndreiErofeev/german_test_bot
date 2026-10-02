#!/usr/bin/env bash
# Local dev against the Telegram emulator (scripts/tg_emulator/server.py):
# the real bot and Mini App, with no Telegram account, phone number or
# tunnel. The chat page is at http://localhost:8090; feedback posts land in
# a second chat tab (a fake admin group). Usage: scripts/dev-emulator.sh
# (Ctrl-C stops everything).
set -euo pipefail
cd "$(dirname "$0")/.."

# Not a real bot token: this bot only ever talks to the emulator.
token="222222:EMULATOR-TOKEN-NOT-A-REAL-BOT"
emu_port=8090
api_port=8030
vite_port=5180
feedback_chat=-1000000000001

pids=()
cleanup() {
  [ ${#pids[@]} -gt 0 ] && kill "${pids[@]}" 2>/dev/null
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT TERM

docker compose up -d db >/dev/null
.venv/bin/python -m alembic upgrade head
# pytest wipes the DB; the seeds are idempotent upserts.
.venv/bin/python -m pipelines.seed >/dev/null
.venv/bin/python -m pipelines.seed_content >/dev/null

.venv/bin/python scripts/tg_emulator/server.py --port "$emu_port" --token "$token" &
pids+=($!)
# The app checks the webhook and sets commands at startup: wait for the emulator.
for _ in $(seq 50); do
  curl -s -o /dev/null "http://127.0.0.1:$emu_port/" && break
  sleep 0.2
done

(cd webapp && VITE_E2E_API_TARGET="http://127.0.0.1:$api_port" exec node_modules/.bin/vite --port "$vite_port" --strictPort) &
pids+=($!)
BOT_TOKEN="$token" BOT_API_BASE="http://127.0.0.1:$emu_port" ENV=dev \
  WEBAPP_URL="http://localhost:$vite_port" FEEDBACK_CHAT_ID="$feedback_chat" \
  .venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port "$api_port" &
pids+=($!)

echo "Chat: http://localhost:$emu_port (Ctrl-C stops everything)"
wait
