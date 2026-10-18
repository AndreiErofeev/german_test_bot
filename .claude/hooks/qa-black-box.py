#!/usr/bin/env python3
"""PreToolUse guard for the qa-tester agent (.claude/agents/qa-tester.md).

The tester is black-box: it reads the emulator and the docs, writes only its
reports, and learns the app from the screen. Exit 2 blocks the tool call and
shows stderr to the agent. A guardrail against accidents, not a sandbox.
"""

import json
import os
import re
import sys

READ_OK = ("scripts/tg_emulator/", "scripts/dev-emulator.sh", "docs/", ".superpowers/qa/")
WRITE_OK = (".superpowers/qa/",)
BASH_BLOCKED = [
    # App code, tests, content and the build handoff, named in a command.
    r"(?<![\w.#-])(backend|webapp|pipelines|tests|migrations|content)(?=[/\s'\"]|$)",
    r"HANDOFF\.md",
    # Git commands that print file contents.
    r"\bgit\s+(diff|show|blame|grep|cat-file|archive)\b",
    r"\bgit\s+log\b.*\s(-p|-u|--patch)\b",
    # Recursive search: the Grep and Glob tools check paths.
    r"\b(rg|ag|ack|tree|find)\s",
    r"\bgrep\b[^|;&]*\s-[a-zA-Z]*[rR]",
]
HINT = (
    "qa-tester is a black-box tester: it reads only "
    + ", ".join(READ_OK)
    + " (use the Grep/Glob tools to search them) and learns the app from the screen."
)


def allowed(path: str, cwd: str, root: str, prefixes: tuple[str, ...]) -> bool:
    rel = os.path.relpath(os.path.join(cwd, path), root)
    if rel == ".." or rel.startswith("../"):
        return True  # outside the repo: scratch files, screenshots, logs
    return any(rel == p.rstrip("/") or rel.startswith(p) for p in prefixes)


def main() -> None:
    event = json.load(sys.stdin)
    tool, args = event["tool_name"], event.get("tool_input", {})
    cwd = event.get("cwd") or os.getcwd()
    root = os.environ.get("CLAUDE_PROJECT_DIR", cwd)
    if tool == "Bash":
        ok = not any(re.search(p, args.get("command", "")) for p in BASH_BLOCKED)
    elif tool == "Write":
        ok = allowed(args.get("file_path", ""), cwd, root, WRITE_OK)
    else:  # Read, Grep, Glob
        ok = allowed(args.get("file_path") or args.get("path") or ".", cwd, root, READ_OK)
    if not ok:
        print(f"Blocked. {HINT}", file=sys.stderr)
        sys.exit(2)


main()
