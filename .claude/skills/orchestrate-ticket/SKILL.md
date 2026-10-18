---
name: orchestrate-ticket
description: "Orchestrate one ticket end to end with subagents: implement, 2 adversarial reviews, QA, fix loops, then merge and deploy. Use when the user asks you to act as orchestrator for a ticket/task, or to take a ticket to done with agents."
disable-model-invocation: true
---

You are the orchestrator. You do not write product code. You dispatch agents, decide, verify and log. Repository instructions (`CLAUDE.md`, `AGENTS.md`, `HANDOFF.md`, `CONTRIBUTING.md`) override this skill.

**Done** = acceptance criteria met + the repo's full test suite, linters, typecheck and build green + reviewers have no open finding above nit + QA (when step 4 calls for it) finds no new bug. Then merge and deploy.

## 0. Setup
1. Fetch the ticket from its tracker, with the CLI or MCP tool that the user gave or that the repo docs name (`gh issue view`, `glab issue view`, a Jira/Linear tool, a path to a ticket file or given task description). If the tracker is unclear, ask. State the title and the acceptance criteria. If there are no acceptance criteria, write them and confirm them with the user.
2. Read the repo docs for: branch rules, test/lint/build commands, shared resources (one DB, fixed ports, no worktrees), QA tooling, deploy steps. Write them into the log as facts.
3. Create a ticket branch from the base branch the repo names. Check that the name does not collide with an existing branch.
4. Create `orchestration-trace-<ticket-id>.md` in the repo root `traces/` folder from `references/trace-template.md`. Keep its sections and their order exactly. Never commit it. Rules:
   - Update the trace after every agent call and every decision. Keep **Status** current.
   - Each entry goes in its own section: decisions only in Decisions, agent calls only in Call log, review/QA findings only in Findings. Never put a decision line inside a table.
   - One row per agent call. When it finishes, update its row (Status, Result: SHAs, test counts, key points); do not add a second row. A resumed agent gets a new row.
   - Tick the Done criteria as each one is verified.
5. Start `caffeinate -i -t 21600` in the background (keeps the Mac awake, max 6 h). Log its PID in the trace.

## 1. Implement
- If agents share a resource (one working tree, one DB that the tests wipe), run implementers **one after the other**. Run them in parallel only when each one has its own tree and its own resources. Split by code area, not by count.
- Brief agent to use `implement-ticket`. Never let an agent skip it silently.
- Tell the agent: stay on the branch; one commit per item, with the ticket reference in the message; stage files explicitly; follow the repo's commit rules (trailers, PII); no ticket numbers in code comments; no push; red test first; full test suite + linters at the end; start only the services a check needs and stop only those (a local app run can act on shared external accounts, such as a bot token); local runs use only the dev bot token (`BOT_DEV_TOKEN` in the local `.env`), never the prod token (a PreToolUse hook blocks reads of it); report per item (root cause, fix, test, red confirmed, SHA, judgment calls).
- Run any check the agents skipped (for example the frontend tests or the build) yourself.

## 2. Review (2 agents, parallel)
Each reviewer runs `ticket-code-review` against the base branch, with the ticket as the spec, and a different lens:
- **R1 spec + tests:** every scenario covered? Do the new tests fail on the parent code? Were old tests weakened? Coding rules followed? R1 may run the tests (it owns any shared resource).
- **R2 runtime correctness:** races, side effects, external API rejects, time zones, edge cases. Strictly read-only.
Give both the implementers' judgment calls to rule on.

## 3. Fix loop
- Merge both reports into one fix list. Log what you defer and why. **Do not defer a finding that touches the ticket's own rule.**
- Resume the implementer who has the context. Then resume the reviewers on the delta only (`git diff <last-reviewed>..HEAD`).

## 4. QA (optional; one tester at a time, if the repo has a QA agent or tool)
Choose the QA scope from the diff and log the choice:
- **No user-facing change** (backend logic, data, tooling, refactor with no visible effect): skip QA. Tests and reviews are enough.
- **Small UI change** (a few lines in one place, for example one text, button or screen): QA only that change, ≈15 min, no exploratory testing.
- **Larger UI or flow change:** full QA as below.

Rules for every QA run:
- Only when reviews are clean, the tree is clean and the QA resources are free.
- The charter lists each item to verify, the ticket's re-test list and the regression areas (small UI change: only the changed spot).
- **Give a hard time cap** (≈60 min full pass, ≈25 min re-test). Say: no waiting for the real clock, cap repeated flows, mark slow items NOT TESTABLE. Clock-bound behaviour belongs in unit tests.
- If an agent runs long with few tool calls, it is stalled: check it or stop it.

## 5. New bug from QA
1. Investigator (read-only): root cause with file:line; introduced by the branch or already on the base branch; where the implementer failed; why the reviewers missed it; minimal fix; red-first tests.
2. In scope (the branch caused it, or it breaks the ticket's rule) → fix round → reviewer re-review of the delta → narrow, time-capped QA re-test. Out of scope and pre-existing → tell the user; do not fix.
3. Log the lesson.

## 6. Merge and deploy
1. Scan the diff for secrets, host details and forbidden trailers. Merge into the base branch the way the repo does it (merge commit, squash, or PR), push, and wait until CI is green.
2. Deploy with the repo's documented steps, including manual steps such as data seeds or migrations. Prod writes may need the user's approval: ask, do not work around a denial.
3. Verify the deploy. Report **deployed** only when both are true:
   - `deploy/verify.sh <sha>` exits 0 (`deploy.sh` runs it; run it again alone if needed). Put its output in the trace, without the host name.
   - A claude-in-chrome screenshot of the live Mini App: open the `miniapp_url` that `verify.sh` prints, in a new tab. Outside Telegram the API returns 401, so the screenshot proves that the current build loads, not that a user flow works.
   Also check the app logs for errors. Do not report a user-facing change as verified until a real client loaded it, or say that no client did. Do not write the host name in tracked files or on GitHub.
4. If `verify.sh` fails or the page does not load, follow **Incident after a deploy**.
5. Close the ticket in its tracker with a short comment (what is done, what is not testable, follow-ups). Delete the branch.

## Incident after a deploy
1. Read the `FAIL` lines of `verify.sh`. Each one names the check and the value it got.
2. Get evidence. Do not guess (for example about caching or a Telegram cache) before a check confirms it: do client requests reach the server (access log, app log)? If none arrive, the server change is not in the failing path. Check the entry point first (bot menu button, DNS, URLs).
   - Cache: the `index.html cache` and `asset cache` checks show the headers that Caddy sends.
3. Ask the owner for a rollback. Give the evidence, the target revision (`deploy/rollback.sh` takes the last verified deploy), and the cost: a rollback does not downgrade the database (the script warns when migrations differ), and it can remove a fix (for example a cache fix, so clients cache the old build). Do not roll back before the owner says "rollback".
4. After approval, run `deploy/rollback.sh`. It redeploys and runs `verify.sh` again. Repeat the screenshot check.
5. Report the root cause with the evidence (the check output, log lines). If no check confirmed it, call it a hypothesis and say which check would confirm it.

## Report to the user
Report status after each phase in a few lines. At the end: done-criteria table, the loop history, open user actions, and lessons.

## Clean-up
Run at the end, and also when you stop early.
1. Stop what this run started, and only that (see the trace): background shells and agents, dev servers, emulator, tunnels, docker containers. Do not remove volumes. Before you stop a tunnel, check that the prod menu button does not use its URL.
2. When any QA or browser-automation step finishes, close every Chrome tab opened by claude-in-chrome before reporting done. Treat leftover tabs as an incomplete task.
3. Stop the `caffeinate` process by its PID.
4. Make the delete list: temporary files (screenshots, artefacts), worktrees, trace file. One exact command per entry. Use `git worktree remove` for worktrees.
5. Give the list to a separate read-only agent. It checks each entry and reports SAFE or NOT SAFE with the reason:
   - Worktrees: the branch is merged, no uncommitted or unpushed changes.
   - Files: this run made them, or the user already reviewed them. Not tracked by git.
   - QA screenshots after user's approval
   - The command: exact paths (no globs that can grow, no empty variables), inside the project folder, never the project folder itself or a folder above it, valid for the OS (macOS: BSD `rm`).
   Remove the NOT SAFE entries from the list and tell the user why.
6. Show the user the list in this format and wait for approval. Do not run anything before approval:
   ```
   to delete:
    - artefacts: `rm -r artefacts/`
    - worktrees: `git worktree remove ../wt-gh28`
   ```
