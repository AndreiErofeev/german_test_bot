# Orchestration trace: <tracker> <ticket-id> — <ticket title>

Local only. Do not commit. Branch: `<branch>` from `<base>` @ `<sha>`. Started: <YYYY-MM-DD>.

## Status
<one line: current phase and what runs now, e.g. "Review round 1: R1 + R2 running">

## Done criteria
- [ ] AC: <each acceptance criterion, short>
- [ ] Checks green: <exact test / lint / typecheck / build commands>
- [ ] Reviews: no open finding above nit
- [ ] QA: <full | small-UI: <spot> | skipped: <reason>>
- [ ] Merged into `<base>`, CI green
- [ ] Deployed and verified (<`deploy/verify.sh` exit 0, Mini App screenshot, logs, real client loaded>)
- [ ] Ticket closed, branch deleted

## Repo facts
- <constraint that shapes the plan, e.g. "one shared DB, tests wipe it → implementers run one after another">
- <test / deploy / QA commands and manual steps found in the repo docs>

## Decisions
- D1 (<date>): <decision>. Why: <reason>.

## Call log
| # | Phase | Agent (model, effort) | Task | Status | Result |
|---|---|---|---|---|---|
| 1 | implement | Impl-A (<model>, <effort>) | <items> | running | |

## Findings
| ID | Source | Severity | Summary | Decision | Fixed in |
|---|---|---|---|---|---|
| F1 | R1 | major | <one line, file:line> | fix / defer / reject: <why> | <sha> |

## Lessons
- L1: <what went wrong> → <what to do next time>

## Open user actions
- <action the user must take, e.g. a prod write that was blocked>
