#!/usr/bin/env bash
# Deploy the committed HEAD to the VPS (issue #2). Run from the repo:
#   deploy/deploy.sh
# DEPLOY_HOST (an ssh host alias) comes from the environment or the
# git-ignored .env; never commit it. Only tracked files are shipped, and the
# server's own .env is never touched.
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
APP_DIR=/opt/german_test_bot
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"

export_dir="$(mktemp -d)"
trap 'rm -rf "$export_dir"' EXIT
git archive HEAD | tar -x -C "$export_dir"
git rev-parse HEAD > "$export_dir/REVISION"

rsync -az --delete --exclude /.env "$export_dir/" "$DEPLOY_HOST:$APP_DIR/"
ssh "$DEPLOY_HOST" "cd $APP_DIR && $COMPOSE up -d --build --remove-orphans && $COMPOSE ps"
echo "deployed $(git rev-parse --short HEAD)"
deploy/verify.sh "$(git rev-parse HEAD)" "$APP_DIR" || {
  echo "deployed, but the prod check FAILED (nothing was rolled back)" >&2
  exit 1
}
