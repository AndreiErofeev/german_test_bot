#!/usr/bin/env bash
# Deploy a commit (default: the committed HEAD) to the VPS (issue #2). Run
# from the repo:
#   deploy/deploy.sh [revision]
# DEPLOY_HOST (an ssh host alias) comes from the environment or the
# git-ignored .env; never commit it. Only tracked files are shipped, and the
# server's own .env is never touched. A deploy that passes deploy/verify.sh
# is appended to the server's DEPLOYS file, which deploy/rollback.sh reads.
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
APP_DIR=/opt/german_test_bot
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
rev="$(git rev-parse --verify "${1:-HEAD}^{commit}")"

export_dir="$(mktemp -d)"
trap 'rm -rf "$export_dir"' EXIT
git archive "$rev" | tar -x -C "$export_dir"
echo "$rev" > "$export_dir/REVISION"

rsync -az --delete --exclude /.env --exclude /DEPLOYS "$export_dir/" "$DEPLOY_HOST:$APP_DIR/"
ssh "$DEPLOY_HOST" "cd $APP_DIR && $COMPOSE up -d --build --remove-orphans && $COMPOSE ps"
echo "deployed ${rev:0:7}"
deploy/verify.sh "$rev" "$APP_DIR" || {
  echo "deployed, but the prod check FAILED (nothing was rolled back; see deploy/rollback.sh)" >&2
  exit 1
}
ssh "$DEPLOY_HOST" "echo $rev >> $APP_DIR/DEPLOYS"
