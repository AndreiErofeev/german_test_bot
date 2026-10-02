# Local issue tickets

Mirror of the GitHub issues, worked by agents. **These files are the source of truth for status.**

## Statuses

`not started` → `ready` (blockers done) → `in progress` (implementer) → `in review` (reviewer gate) → `in test` (optional tester gate) → `done` (merged to main)

## Rules

- An issue moves to `ready` only when everything in `blocked_by` is `done`.
- Separation of duties: the implementing agent never reviews or tests its own issue.
- Implementer sets `in progress` when starting and `in review` when handing off; tester sets `in test`; the controller sets `done` at merge.
- Every status change is appended to the ticket's Status log with a date.
- Work happens on the ticket's `branch`; merge to `main` only after review approval (and test pass where required).
- Test stage is required for issues 1, 5, 11, 15; optional elsewhere (controller decides).
- Done tickets are deleted from this folder. To read one, use git history: `git log --all -- 'docs/issues/NN-*'`.
