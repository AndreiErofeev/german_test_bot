---
name: tdd
description: Test-driven development for Python with pytest. Use when the user wants to build a feature or fix a bug test-first, mentions TDD, "red-green", "red-green-refactor" or "write the test first", or asks for behavior or integration tests for Python services, APIs, bots, workers, CLIs or storage code. Also use when another skill (implement-ticket, implement-spec) says to drive the work with tdd.
---

# Test-Driven Development

TDD is the red → green loop. This skill makes it produce tests worth keeping. Apply every section on every cycle, not only at the end.

## Before the first test

1. Read repo instructions (`AGENTS.md`, `CLAUDE.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`) and `pyproject.toml`: test command, lint/typecheck tools, asyncio mode, test conventions. They override this skill.
2. Read `CONTEXT.md` if it exists; match its domain vocabulary in test names and interfaces. Obey ADRs (`docs/adr/`) for the area.
3. Read nearby tests and every `conftest.py` on their path. Reuse their fixtures, fakes and factories; do not make parallel versions.
4. Agree the seams.

## Good tests

Verify behavior through a public interface, not implementation. The code can change completely; the test must not. Name it like a spec (`test_checkout_with_valid_cart_creates_order`) so it says which capability exists and survives refactors. Examples: [tests.md](tests.md). What to fake: [mocking.md](mocking.md).

## Seams

A **seam** is the public boundary where you observe behavior without reaching inside: HTTP route, message/update handler, CLI command, public service function, repository interface. Tests live only at seams.

**Test only at pre-agreed seams.** Before any test, list the seams and confirm them with the user: "What's the public interface, and which seams should we test?" You cannot test everything; this puts effort on critical paths and complex logic, not every edge case.

If you cannot ask (non-interactive run, or told to continue without questions), take seams from the spec, ticket or repo instructions, prefer the highest seam that reaches the behavior, and state them at the start of your report.

If the interface shape is in question (module depth, seam location, what to expose), load the `codebase-design` skill if installed, for module/interface/depth/seam/adapter/leverage/locality vocabulary. Use it as a reference, not a session to run.

## Anti-patterns

- **Implementation-coupled**: `mock.patch` on code you own (`"app.orders._price_items"`), `Mock()` in place of the code under test, calling `_private` functions or reading `_private` attributes, `assert_called_*`/`call_count`/`mock_calls` order on your own code, a HOW name (`test_calls_repo_save`), or verifying through a side channel (raw SQL, file contents, logs) when the interface can show the result. Tell: it breaks on a refactor that keeps behavior.
- **Tautological**: expected value computed the way the code does (`assert add(a, b) == a + b`, `expected = sum(i.price for i in items)`), a constant asserted equal to itself, or a fake asserted to return what the test gave it. Passes by construction. Take expected values from an independent source: known literal, worked example, spec.
- **Cannot fail**: no assertion, `assert result` on an always-truthy object, `pytest.raises(Exception)` without `match=`, broad `try/except` in the test. Passes when the feature is broken.
- **Horizontal slicing**: all tests first, then all code. Bulk tests verify *imagined* behavior and shape, not user-facing behavior, and fix test structure before you understand the implementation. Work in **vertical slices**: each test is a **tracer bullet** that uses what the last cycle taught.

## Loop

1. **Red.** One failing test at an agreed seam. Run only it (`pytest tests/test_orders.py::TestCheckout::test_rejects_empty_cart -x`). It must fail for the expected reason: an assertion on the missing behavior, or `ImportError`/`AttributeError` for the new name only. A typo, fixture error or broken setup is not red; fix it. A test that passes at once proves nothing: change it, or the slice is done.
2. **Green.** Only enough code to pass; no anticipated tests or speculative features. Run the test, then its file.
3. **Next slice.** One seam, one test, one minimal implementation per cycle.

- **Bug fix**: first reproduce it as a failing test at the seam where it was seen. Find why existing tests missed it; if one covers that behavior, extend it.
- **No refactoring in the loop**; it belongs to review (`code-review` skill). Clean up only what green needs.
- Run repo typecheck and lint regularly; full suite once at the end.

## Before you finish

- Reread each new test; if it passes with the feature deleted, fix or delete it.
- Merge near-duplicates with `pytest.mark.parametrize`.
- Report: seams, tests added, red evidence per slice (command + failure reason), full-suite/typecheck/lint results.
