---
name: implement-ticket
description: "Implement one ticket or small bounded change test-first with the tdd skill."
---

Implement one ticket or bounded change so that it meets its acceptance criteria. Repository instructions (`AGENTS.md`, `CLAUDE.md`, `CODING_STANDARDS.md`) override this skill.

1. If the user gives a ticket reference, fetch it from the issue tracker (for example, `gh issue view <number>`) and state its title. If the reference is ambiguous, ask.
2. Load the `tdd` skill and follow it to build the change.
3. After each change, run the typechecker and the affected test file. Run the full test suite once at the end.
4. Commit the work on the ticket branch. Put the ticket reference in the commit message, so that reviews can find the ticket.
5. Before you finish, report the status of each acceptance criterion.

Read and follow instructuins from `references/CODING_RULES.md` before the implementation