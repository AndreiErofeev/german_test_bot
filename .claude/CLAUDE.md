# CLAUDE.md

## How talk to user
- When a reply (an explanation, a clarification, or an answer to a question) is longer than 5 sentences, start it with a 1–2 line TL;DR.
- When you ask me a question and I reply with a question of my own, answer mine first, stop and wait for my decision. A question back means I'm still deciding.
- Write long texts (replies longer than 5 sentences, and long text in files) in ASD-STE100 (Simplified Technical English). Write short replies in normal English.


## Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

## Branches

- `main` = what prod runs. Product work: branch from `main`, merge into `main`.
- `development` = `main` + dev-only tooling (e.g. `scripts/dev-telegram.sh`). Dev-only work: branch from `development`, merge into `development`. Changes flow one way: `main` → `development`.
- A GitHub Action merges every push to `main` into `development`. If it fails on a conflict, merge `main` into `development` locally and push.
- Delete a feature branch after its merge.

## Deploys

- The bot has no real users yet. A deploy does not need to protect live users or sessions.

## Docs to keep current

- `docs/user-flow.md`: Mermaid diagrams of user actions, question status (SRS) and readiness. When a change affects one of them (new screen or command, SRS constants, learned rule, readiness formula, exam format), update the diagram in the same branch. Quote node labels; do not use `%` or `~` in them (some renderers fail).

## Debugging
- Before blaming external factors (phone/Telegram cache, model behavior, flaky infra), first rule out our own code, config, and scripts with a concrete check.
- Never say 'verified' or 'fixed' without showing the evidence (command output, screenshot, or request/response).