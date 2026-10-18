#!/usr/bin/env python3
"""PreToolUse guard: agents never read the prod bot token.

The prod token lives only in the server's .env. deploy/deploy.sh, verify.sh
and rollback.sh read it there, so a bare call to one of them is allowed.
Every other Bash command that names a prod secret location is blocked.
Implementers and QA use BOT_DEV_TOKEN from the local .env. Exit 2 blocks
the tool call and shows stderr to the agent. A guardrail against accidents,
not a sandbox.
"""

import json
import re
import sys

# A bare deploy script call, with plain arguments and no chained command.
DEPLOY_SCRIPT = re.compile(r"\s*(\S*/)?deploy/(deploy|verify|rollback)\.sh(\s+[\w.^~/-]+)*\s*")
BLOCKED = [
    r"\.env\.prod\b",
    r"\bPROD_BOT_TOKEN\b",
    r"/opt/german_test_bot/\.env\b",
    r"\b(scp|rsync)\b.*:\S*\.env\b",
]
# On the server, also the token itself and anything that dumps the
# environment of the running app.
BLOCKED_OVER_SSH = [
    r"\bBOT_TOKEN\b",
    r"\.env\b",
    r"\bprintenv\b",
    r"/proc/\S*/environ",
    r"\bdocker\s+(container\s+)?inspect\b",
    r"\bcompose\b.*\bconfig\b",
]
HINT = (
    "Blocked: this command can read the prod bot token. Only deploy/deploy.sh, "
    "deploy/verify.sh and deploy/rollback.sh read it, on the server. "
    "For local runs, use BOT_DEV_TOKEN from the local .env."
)


def blocked(command: str) -> bool:
    if DEPLOY_SCRIPT.fullmatch(command):
        return False
    patterns = BLOCKED + (BLOCKED_OVER_SSH if re.search(r"\bssh\b", command) else [])
    return any(re.search(p, command) for p in patterns)


def main() -> None:
    event = json.load(sys.stdin)
    if event.get("tool_name") != "Bash":
        return
    if blocked(event.get("tool_input", {}).get("command", "")):
        print(HINT, file=sys.stderr)
        sys.exit(2)


main()
