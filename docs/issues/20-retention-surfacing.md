---
id: 20
title: "Retention surfacing: one-tap reminder offer + cold-start dashboard"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: [19]
branch: issue-20-retention-surfacing
---

## What to build

UX review F4 + F7 (docs/2026-07-12-ux-review.md). The reminder — the core retention mechanic — is reachable only via typed /reminder or the settings dropdown; new users see a demoralizing 0% dashboard.

1. **Bot reminder offer** (F4): the first time a user ends a practice session (taps Stop, or hits the no-more-questions state) while `reminder_time IS NULL` and no offer was made before, send a one-tap localized offer reusing the existing `reminder_keyboard` (preset hours + off). Offered at most once ever: migration 0010 adds `users.reminder_offered_at` (nullable timestamp). Declining ("off") or ignoring never re-offers.
2. **Cold-start dashboard** (F7): when the user has zero attempts, the Mini App dashboard replaces the readiness hero with an encouraging localized empty state ("Übe ein paar Fragen, um deine Bestehenschance freizuschalten") instead of "0%". The dashboard payload needs an attempts signal (e.g. `has_attempts` or reuse a zero `attempted` mastery count — pick the cleanest, document it). When `bundesland` is unset, show a nudge linking to the settings view.

## Acceptance criteria
- [x] Reminder offer sent exactly once per user, only when opted out, at Stop/no-more moments (tests incl. the never-re-offer path); migration 0010 round-trips
- [x] Dashboard renders the empty state at zero attempts and the readiness hero afterwards; un-onboarded users see the settings nudge (tests)
- [x] All new strings in de/en/ru/tr on both surfaces

## Blocked by
- #19 (touches the same practice stop/no-more code paths)

## Status log

- 2026-07-12 — ticket created from UX review F4/F7
- 2026-07-12 — in progress: picked up mid-run work already on the branch and audited it in full against the brief before continuing. Backend: migration 0010 (`users.reminder_offered_at`, nullable timestamp); `backend.core.reminders.should_offer_reminder`/`mark_reminder_offered`; `backend/bot/handlers/practice.py` `_offer_reminder_if_eligible` called from both end states (`send_question`'s no-more-questions branch, `handle_stop`), stamped at send time so a decline/ignore never re-offers, and gated behind the existing `try_edit` test-and-set so duplicate Stop taps don't double-offer. Offer reuses `reminder_keyboard`/`rem:set:`/`rem:off` verbatim — confirmed those handlers act only on `callback.message`/`user`, not on how the message got there, so tapping an hour from the offer just works. Dashboard: `Dashboard.has_attempts` (bool, reused from the same query that already computes `streak_days` — no extra query) is the cold-start signal; `GET /api/me/dashboard` also now returns `bundesland` read straight off the loaded `User` row (picked over adding a query to `build_dashboard`, since the route already has the row). Frontend: `ReadinessHero` renders a localized empty state when `hasAttempts` is false; `Dashboard` shows a `bundesland-nudge` button (reuses the existing `onOpenSettings` prop already wired in `App.tsx` — no new navigation plumbing needed) when `bundesland` is null. New strings (`reminder_offer` backend; `readinessEmptyTitle`/`readinessEmptyBody`/`bundeslandNudge` frontend) in de/en/ru/tr on both surfaces, reusing existing CSS classes (no new styles needed).
- 2026-07-12 — in review: verified rather than trusted the inherited work — read every diff line, traced call sites, checked tone/register consistency of the RU/TR/DE strings against existing app strings (formal/informal register matches: RU stays formal "Вы"-form throughout, TR/DE stay informal). Full backend suite 427/427 green (412 baseline + 15 new), ruff clean. Migration 0010 round-trip verified live (upgrade→downgrade→upgrade, `alembic current` confirms head both times). Frontend: vitest 65/65 (61 baseline + 4 new), `tsc && vite build` clean. No code changes were needed beyond the ticket bookkeeping itself — the inherited implementation was complete and correct.
- 2026-07-12 — review approved (Sonnet; TR register fix applied by controller: siz-form for the two new frontend strings); merged to main (done)
