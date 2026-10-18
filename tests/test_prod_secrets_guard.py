"""The PreToolUse hook that keeps agents away from the prod bot token."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).parent.parent / ".claude" / "hooks" / "prod-secrets-guard.py"


def run_hook(command: str) -> subprocess.CompletedProcess:
    event = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True
    )


@pytest.mark.parametrize(
    "command",
    [
        "cat .env.prod",
        "source .env.prod && echo ok",
        "echo $PROD_BOT_TOKEN",
        "ssh prodhost cat /opt/german_test_bot/.env",
        "ssh prodhost 'cd /opt/german_test_bot && grep TOKEN .env'",
        'ssh "$DEPLOY_HOST" "sed -n s/^BOT_TOKEN=//p /opt/german_test_bot/.env"',
        "scp prodhost:/opt/german_test_bot/.env /tmp/x",
        "ssh prodhost 'docker compose exec app printenv'",
        "ssh prodhost 'docker inspect german_test_bot-app-1'",
        "ssh prodhost 'cat /proc/1/environ'",
        "ssh prodhost 'cd /opt/german_test_bot && docker compose config'",
        "deploy/deploy.sh; cat .env.prod",
    ],
)
def test_blocks_reads_of_the_prod_token(command):
    result = run_hook(command)

    assert result.returncode == 2
    assert result.stderr.startswith("Blocked: ")


@pytest.mark.parametrize(
    "command",
    [
        "deploy/deploy.sh",
        "deploy/deploy.sh 4ef7dca",
        "./deploy/verify.sh",
        "deploy/rollback.sh",
        "/Users/x/german_test_bot/deploy/rollback.sh HEAD~1",
        "grep BOT_DEV_TOKEN .env",
        "cat .env.example",
        "grep -n bot_token backend/core/config.py",
        "ssh prodhost 'cat /opt/german_test_bot/REVISION'",
        "ssh prodhost 'cd /opt/german_test_bot && docker compose logs --tail 50 app'",
    ],
)
def test_allows_deploy_scripts_and_dev_work(command):
    assert run_hook(command).returncode == 0


def test_ignores_other_tools():
    event = {"tool_name": "Read", "tool_input": {"file_path": "README.md"}}
    result = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True
    )

    assert result.returncode == 0
