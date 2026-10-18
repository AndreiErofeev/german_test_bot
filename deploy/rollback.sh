#!/usr/bin/env bash
# Redeploy the last good revision before the one that runs now:
#   deploy/rollback.sh [revision]
# Without an argument it takes the newest entry in the server's DEPLOYS file
# (deploy.sh appends each verified deploy) that differs from REVISION.
# deploy.sh then rebuilds that revision and runs deploy/verify.sh on it.
# Cost: it does not downgrade the database. Check the migrations between the
# two revisions first (git diff --stat <old>..<new> -- migrations/).
set -euo pipefail
cd "$(dirname "$0")/.."
DEPLOY_HOST="${DEPLOY_HOST:-$(sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)}"
: "${DEPLOY_HOST:?set DEPLOY_HOST in .env (an ssh host alias)}"
APP_DIR=/opt/german_test_bot

if [ $# -ge 1 ]; then
  target="$1"
else
  target="$(ssh "$DEPLOY_HOST" "cd $APP_DIR && cur=\$(cat REVISION) && grep -vx \"\$cur\" DEPLOYS 2>/dev/null | tail -1" || true)"
  [ -n "$target" ] || {
    echo "no earlier verified deploy in $APP_DIR/DEPLOYS; pass a revision" >&2
    exit 1
  }
fi
target="$(git rev-parse --verify "$target^{commit}")"
current="$(ssh "$DEPLOY_HOST" "cat $APP_DIR/REVISION")"
if ! git diff --quiet "$target" "$current" -- migrations/ 2>/dev/null; then
  echo "warning: migrations differ between ${target:0:7} and ${current:0:7}; the database is not downgraded" >&2
fi
echo "rolling back ${current:0:7} -> ${target:0:7}"
exec deploy/deploy.sh "$target"
