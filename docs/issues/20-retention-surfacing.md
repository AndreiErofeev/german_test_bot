---
id: 20
title: "Retention surfacing: one-tap reminder offer + cold-start dashboard"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: [19]
branch: issue-20-retention-surfacing
---

## What to build

UX review F4 + F7 (docs/2026-07-12-ux-review.md). The reminder — the core retention mechanic — is reachable only via typed /reminder or the settings dropdown; new users see a demoralizing 0% dashboard.

1. **Bot reminder offer** (F4): the first time a user ends a practice session (taps Stop, or hits the no-more-questions state) while `reminder_time IS NULL` and no offer was made before, send a one-tap localized offer reusing the existing `reminder_keyboard` (preset hours + off). Offered at most once ever: migration 0010 adds `users.reminder_offered_at` (nullable timestamp). Declining ("off") or ignoring never re-offers.
2. **Cold-start dashboard** (F7): when the user has zero attempts, the Mini App dashboard replaces the readiness hero with an encouraging localized empty state ("Übe ein paar Fragen, um deine Bestehenschance freizuschalten") instead of "0%". The dashboard payload needs an attempts signal (e.g. `has_attempts` or reuse a zero `attempted` mastery count — pick the cleanest, document it). When `bundesland` is unset, show a nudge linking to the settings view.

## Acceptance criteria
- [ ] Reminder offer sent exactly once per user, only when opted out, at Stop/no-more moments (tests incl. the never-re-offer path); migration 0010 round-trips
- [ ] Dashboard renders the empty state at zero attempts and the readiness hero afterwards; un-onboarded users see the settings nudge (tests)
- [ ] All new strings in de/en/ru/tr on both surfaces

## Blocked by
- #19 (touches the same practice stop/no-more code paths)

## Status log

- 2026-07-12 — ticket created from UX review F4/F7
