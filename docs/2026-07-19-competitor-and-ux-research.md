# Competitor + UX research — bot + Mini App (2026-07-19)

Two parallel research streams run pre-deployment, then reconciled by a
coordinator verification pass:

1. **Competitor analysis** — @GermanoidBot vs. the "Leben in Deutschland" app
   field. Competitor claims fetched from live store listings / sites on
   2026-07-19 (URLs inline); our-product claims grounded in the design doc and
   `HANDOFF.md`.
2. **UX click-through** — hands-on drive of the Mini App (Playwright, 400×850
   phone viewport, seeded fresh test user `900000001` against local
   backend :8010). 34 screenshots + console/network capture.

Scope: this doc is the durable record. The raw reports and all screenshots live
**outside the repo** (agent scratchpad) and are not copied in — every finding
below stands on text alone. Where the raw reports contained errors the
coordinator caught, this doc carries the corrected version; see §4.

This extends the earlier `docs/2026-07-12-ux-review.md` (findings F1–F8, mostly
closed by the 17–20/22 UX run). Items already covered there are referenced, not
re-reported.

---

## 1. Competitor analysis

### Apps examined

The name is generic — 15–20 similarly-named apps from unrelated developers — but
**two clear volume leaders exist** (see correction C: the original pass concluded
no dominant app existed, having sized the iOS leader off the wrong storefront).
Picked by real install / rating signal, not search rank:

| App | Platform | Signal | Source |
|---|---|---|---|
| **"Leben In Deutschland Test"** (Adalbero Guimaraes) — primary baseline, volume leader | Android only | 500K+ installs, 4.2–4.3★ (~1.6K ratings) | [Play](https://play.google.com/store/apps/details?id=com.adalbero.app.lebenindeutchland), [AppAgg](https://appagg.com/android/education/leben-in-deutschland-test-28466937.html?hl=en), [APKCombo](https://apkcombo.com/leben-in-deutschland-test/com.adalbero.app.lebenindeutchland/) |
| **"Leben in DE"** (Meri / Mihran Dovlatyan) — **iOS market leader**, co-primary baseline | iOS + Android | **42,301 ratings, 4.8★** (DE storefront); app claims 850K+ users, 45K ratings; #29 free in Education | [App Store DE](https://apps.apple.com/de/app/leben-in-de/id1192572714), [Play](https://play.google.com/store/apps/details?id=com.meri.dovlatyan.leben.in.de) |
| "Leben in Deutschland - Test" (Migrando GmbH) — law-firm-backed | iOS + Android | too new to rate | [migrando.de](https://migrando.de/en/einbuergerungstest-app/), [Play](https://play.google.com/store/apps/details?id=com.migrando.einburgerungstest), [App Store](https://apps.apple.com/us/app/leben-in-deutschland-test/id6749071384) |
| "Einbürgerungstest: Deutschland" (TuesdayCoding GmbH) — feature-complete, tiny | iOS | 4 ratings, 5.0★ | [App Store](https://apps.apple.com/us/app/einb%C3%BCrgerungstest-deutschland/id1584386374) |

**BAMF (official):** [oet.bamf.de](https://www.bamf.de/DE/Themen/Integration/ZugewanderteTeilnehmende/OnlineTestcenter/online-testcenter-node.html)
is a free government web portal covering all 310 questions with per-question
right-answer feedback, UI in DE/EN/TR/RU/FR/AR, plus downloadable PDFs. It is the
canonical catalog source (every app, ours included, is built on it) but has no
accounts, progress tracking, SRS, explanations, or mock-exam scoring — not a
product competitor, but the free fallback every user already has.

### Feature matrix (compressed to high-signal rows)

**Have** = merged to main per `HANDOFF.md`. **Partial** = designed/weaker.
**Missing** = not in scope.

| Feature | Competitors | Us | Note |
|---|---|---|---|
| Catalog size | 310 (300 + 10/state), all apps | **Have — 460** (300 + 160 = 10×16 states) | We hold every state's slice, not one. |
| Practice + "repeat wrong" bucket | Yes, all | **Have** | |
| **Real SRS (SM-2 intervals/ease)** | **Not found in any listing** — only flat "wrong answers" buckets | **Have** — `srs_state` (interval/ease/due/streak/lapses) | Genuine, verifiable gap on their side. Differentiator. |
| Mock exam (33 Q / timed) | Yes, all | **Have** — 33 Q / 60 min / pass 17 / result + review | |
| Post-exam review w/ explanations | Unverified in any listing | **Have** | |
| Stats / progress | Yes (Adalbero, Dovlatyan, Migrando) | **Have** — readiness score, streak, due count, per-topic mastery, weakest questions | Ours reads as a dashboard, not a tally. |
| Per-topic mastery breakdown | Unverified | **Have (basic)** — coarse; formal taxonomy is parked #23 | |
| **Manual bookmark / pin / tag** | Yes — Adalbero, Migrando, TuesdayCoding | **Missing** | SRS surfaces hard Qs automatically, but no manual pin. Product gap. |
| **Keyword search** | Yes — Adalbero, TuesdayCoding | **Missing** | Minor day-to-day, matters for "where was that Grundgesetz question". |
| Translations (# languages) | **Dovlatyan ~12 (verified 2026-07-20)** incl. AR (Syrian + Iraqi), FA, UK, PL, RO, IT, SQ; TuesdayCoding EN+DE; Adalbero present, count unverified | **Partial — 4** (DE + EN/RU/TR) | AR deferred to v2 despite being top-need (see gaps). |
| **Browse the full catalog (position + prev/next)** | **Yes — the leader's *primary* mode** (`55 von 310`, persistent answer state) | **Missing** | Added 2026-07-20; missed by the original capability-only pass. Ticket #33. |
| **Inline (non-collapsed) translation per option** | Yes — Dovlatyan, always-on under every line | **Partial** — behind a `<details>` expander, options numbered separately | Most-used interaction for this audience; we are worse. Ticket #31. |
| Per-question AI explanation + mnemonic, per-language, free | Migrando (lawyer-written, not AI, not per-lang); TuesdayCoding (explanations); others none | **Have** — ~1,840 pre-generated texts, free "Why?" | Explanations exist elsewhere; the per-language AI + mnemonic + free/unlimited combo is unmatched in what we found. |
| Live AI tutor / follow-up chat | Not found anywhere | **Partial — designed, unbuilt** (v1.5) | |
| Image questions | Presumed (full catalog), unverified | **Have** — first-class | |
| **Text-to-speech** | Adalbero reads questions aloud | **Missing** | Low priority — written exam. |
| Reminders | TuesdayCoding daily; others unverified | **Have** — opt-in daily, via Telegram message | |
| **Dark mode** | Dovlatyan yes; Adalbero since v1.15.0 (Feb 2026) | **Have** — see correction A | Mini App inherits host Telegram theme incl. dark. |
| Offline | Native apps ship offline catalogs | **Missing, structural** | Bot needs Telegram; Mini App is a hosted web view. Accepted platform tradeoff, not a backlog item. |
| Chat-native practice UX | N/A (all are standard quiz UIs) | **Have — structural differentiator** | Practice is a Telegram chat thread. |
| Price / ads | Mixed (free+ads / IAP / sub) | **Partial** — v1 fully free, no payments built; freemium designed for v1.5 | |

> **Correction A (verified):** dark mode is **Have**, not a gap. The Mini App's
> `webapp/src/telegram.ts` `applyTelegramTheme()` maps the host client's
> `themeParams` onto `--tg-theme-*` CSS variables (`webapp/src/styles.css`), so
> the app inherits the user's Telegram theme including dark. The static CSS
> fallbacks are light-mode and only apply outside Telegram. The raw comparative
> report marked this "not addressed" — that was wrong.

### Learning-flow comparison vs. "Leben in DE" (added 2026-07-20)

The matrix above compares **capabilities**; this subsection compares **screens**,
from the 16 App Store screenshots of the iOS leader. The distinction matters: on
capabilities we lead almost everywhere, but a user's first ten minutes are spent
entirely inside the question view, and there the incumbent is better than us in
three specific ways. Their entire app is three home-screen entries —
`Alle Fragen (310)` / `Markierte Fragen (5)` / `Test (33)` — plus a settings
gear. Tiny surface area, heavily polished.

1. **Browsable catalog with position — we have no equivalent.** Their primary
   mode pages through the pool with `<vorherige — 55 von 310 — nächste>` and
   persistent per-question answer state (red = your wrong pick, green = correct,
   grey = untouched) that survives navigating away and back. It reads as a study
   sheet. Our practice is an SRS-chosen, unbounded, one-way stream with no
   position, no back, and no way to read the catalog through once. Also note
   `55 von 310` is an honest coverage signal we lack — cf. U3. → **ticket #33**.
2. **Inline translation beats our expander.** They render the translation as
   secondary text under the stem *and* under every option, always on. We hide it
   behind `<details>` and number the translated options separately, so mapping
   one back to its German card means counting. This is the most-used interaction
   in the product for this audience. → **ticket #31**, superseding U15.
3. **Their review set is transparent and user-editable; our SRS is neither.**
   Manual `Markieren`/`Entmarkieren` per question, plus two settings toggles
   (auto-mark wrong, auto-unmark once correct) and a first-run prompt offering
   auto-marking. Their user always knows what is queued and why, and can remove
   it. Our SRS is better pedagogy but invisible and uncontrollable — which is
   the second root of U2: a repeated question only reads as *broken* when you
   have no model of, and no lever on, the queue. → **ticket #32** (complements
   #27; neither replaces the other).

**Checked and already fine:** the exam result screen. Theirs shows a verdict plus
the stated threshold; `webapp/src/components/ExamScreen.tsx:220-228` already
renders `✅ Bestanden`/`❌ Nicht bestanden` and `Bestehensgrenze: 17/33`. No work
needed — U11 remains a *dashboard readiness* issue (#29), not a result-screen one.

**Confirmed absent from their app** across all 16 screenshots and the settings
page: explanations of any kind, SRS/scheduling, any stats or progress dashboard,
streaks, reminders/notifications, accounts or cross-device sync, search, topic
breakdown; 310 questions (one Bundesland at a time) vs. our 460. Our
differentiators hold up — the strategic read is that **we win the layer above the
question and they win the question itself.**

**Languages, corrected:** their App Store *localization* field lists 4 languages
(DE/EN/RU/TR — coincidentally our exact set), but that is app chrome. Question
translation is a separate system covering ~12 languages — the in-app flag row
shows EN, PL, UK, RO, IT, RU, TR, FA, AR (Syrian), AR (Iraqi), and the March 2026
release note adds Albanian. This upgrades gap 2 below from "self-identified" to
"the market leader ships both Arabic dialects, Farsi and Ukrainian, and
advertises the flag row as a headline feature."

### Gap analysis (ranked by test-prep impact)

1. **Not deployed yet** — dwarfs every feature gap. Deploy (#2) is owner-deferred;
   the bot runs local long-polling only. Already-tracked, not a new finding.
2. **Arabic missing despite being the top-need language by our own numbers.** The
   design doc cites Syrian nationals at ~28% of 2024 naturalizations as the
   rationale for prioritizing AR/UK — yet v1 ships DE+EN+RU+TR, AR deferred to v2.
   **The market leader ships ~12 translation languages including both Arabic
   dialects, Farsi and Ukrainian, and advertises the flag row as a headline
   feature** (verified 2026-07-20). Most defensible content gap; self-identified
   and now externally confirmed.
3. **No manual bookmark/pin.** All three feature apps have it; cheap; high perceived
   control; complements (doesn't duplicate) SRS. **Promoted 2026-07-20 → ticket
   #32**: it is one of only three entries on the market leader's home screen, and
   it is also the fix for the *opacity* half of U2.
3b. **No browse mode.** New 2026-07-20 → ticket #33; see the learning-flow
   subsection above. Ranks alongside (3) on impact but is the larger build.
4. **No keyword search.** Two of four competitors offer it. Minor.
5. **Live AI tutor + premium** — designed, unbuilt (v1.5); correctly not blocking.
6. **No TTS** — Adalbero's 500K app reads aloud; low priority for a written exam.
7. **Offline** — structurally out of reach; accepted platform tradeoff.

### Our differentiators

Real SRS (no competitor listing describes interval scheduling); free/unlimited
per-language AI explanation **+** mnemonic per question; planned live AI tutor
(nobody offers conversational Q&A); readiness score (est. pass probability)
instead of raw percent-correct; Telegram-native distribution + UX (practice in a
chat the user already has open, reminders as messages with no OS-permission
prompt, share-to-group growth loop); full 160-question state coverage; GDPR
`/delete_me` + live feedback→admin-group bridge.

---

## 2. UX click-through findings

### Journey

Drove, in order: cold-start dashboard → practice (11 answers, deliberate wrongs,
EN/RU translation toggle, "Why?", Stop) → exam (framing → started → answered,
hard-reload resume, in-app Quit resume, three full 33-Q exams: 6/33, 12/33,
13/33, result cards, full review walkthroughs) → settings (UI lang EN↔DE,
translation lang EN↔RU, translation toggle, Bundesland BY↔BE, reminder select,
feedback form) → warm dashboard.

**Worked:** every flow reachable and functional — auth, practice loop, exam with
server-side timer and robust leave/resume (verified twice), review mode, settings
persistence across reloads, i18n, image questions, feedback form. **Console
completely clean** across the whole session: 0 errors / warnings / page errors /
failed requests. No layout breakage at 400px anywhere. No blockers.

**Could not verify (outside Telegram):**
- **Telegram-native chrome** — BackButton / MainButton / theme; SDK stubbed. So
  whether the exam framing screen is escapable via native back is untested.
- **Slow-network / loading states** — local latency ≈0, transitions instant;
  spinner/skeleton behavior unobservable.
- **Practice-mode image rendering** — no image question surfaced in practice
  (only exam + review).
- Feedback form not submitted (Send disabled until text entered; renders fine).

### Findings

Severity: major / minor / polish. Type: **bug** (broken/incorrect) / **UX**
(works but confusing). Code anchors marked *(verified)* were confirmed against
source by the coordinator; others are observation-verified from screenshots and
consistent with the code.

| # | Sev · Type | Screen | Finding | Anchor / cause |
|---|---|---|---|---|
| U1 | major · UX | Exam result/review | After leaving the result screen, the finished exam's result **and** its "Review mistakes" are unreachable; dashboard shows no exam history. An interrupted user loses their review. | **Frontend-only gap (verified):** `GET /api/exam/state` already returns `last_result` for the most recent finished exam on every call, and the review endpoint stays available. `ExamScreen` mount effect `webapp/src/components/ExamScreen.tsx:73–86` ignores `last_result` and renders the framing screen **deliberately** (so a user can start a new exam). Fix is a **UI entry point**, not backend. Cheap. |
| U2 | major · UX | Practice | Wrongly-answered question re-served immediately and repeatedly — same question 5× within one 8-Q session (general #78). Reads as broken. | **Structural (verified):** `backend/core/srs.py` resets interval to 0 on a wrong answer (due immediately); `backend/core/practice_selection.py` `NEW_QUESTION_EVERY = 4` interleaves, remaining picks serve the most-overdue due question. A fresh user's due bucket holds only just-failed questions → immediate re-serves are guaranteed. |
| U3 | minor · bug | Dashboard | "Mastery N/310" widget conflates two metrics: the **bar** tracks all-time accuracy, the **label** tracks distinct questions attempted — so the fill (e.g. 31%) never matches the count (91/310 ≈ 29%), and the count jumped +10 instantly for 10 unscored mid-exam answers. After three failed exams it reads "Mastery 91/310". | **Verified:** `backend/core/dashboard.py` `MasteryEntry` — `mastery` = all-time accuracy (drives bar), `attempted` = distinct questions attempted (drives label). Exam answers create `Attempt` rows, so mid-exam answers move the label. |
| U4 | minor · bug | Dashboard | Streak pluralization: "1 days" (EN) / "1 Tage" (DE) — both wrong for n=1. | **Verified:** `webapp/src/i18n.ts` lines 102 and 168 — static "Tage"/"days", no n=1 form. |
| U5 | minor · UX | Exam result | "Weakest topics" shows bare IDs ("general #217", "BY #8"), no question text; and they're questions, not topics. Dashboard's weakest list *does* show text — inconsistent. | **Verified:** payload items are `{scope, catalog_number, topic}` with no question text, and `topic` is always `null` while the topic taxonomy (parked #23) is unbuilt — so the UI can only show IDs. Narrower residual of 2026-07-12 F6 (dashboard side now shows text; exam-result side does not). |
| U6 | minor · UX | Exam framing | No back/cancel on the framing screen — "Start" is the only control; an accidental Exam tap has no in-app escape (native back unverified). | Residual of 2026-07-12 F2 (framing screen + in-exam "Quit (progress is kept)" now exist; the framing screen's own back is the leftover). |
| U7 | minor · UX | Practice | No session summary on Stop (jumps straight to dashboard, no "you got X/Y") and no in-session progress; practice is an unbounded stream. | Observation-verified. |
| U8 | minor · UX | Dashboard | "Due for review: 2" sits directly above a 5-item "Questions to review" list — two different concepts (SRS-due vs. weakest), near-identical EN names. German labels ("Fällige Wiederholungen" vs. "Schwächste Fragen") separate them better. | Observation-verified. |
| U9 | minor · UX | Settings | Bundesland change applies silently — no confirmation/explanation that the 10 state-specific questions swap. | Observation-verified. |
| U10 | minor · UX | Settings | No optimistic UI — checkbox/selects only update after the server round-trip; tap visibly lags. Risky feel on slow mobile. | Observation-verified (tripped the automation's toggle assertion; the change did persist). |
| U11 | minor · UX | Dashboard | Readiness stays pinned at "0% Estimated chance of passing" through ~90 answers and 3 exams — honest but demotivating; it also unlocked already showing 0%, making the unlock ceremony feel pointless. | Observation-verified. Distinct from 2026-07-12 F7 (cold-start card, now good). |
| U12 | polish · UX | Exam/review | Image question shows its text twice (baked into the bitmap + card text below). | Observation-verified. |
| U13 | polish · UX | Exam | On resume, the current question's options reshuffle to a different order than before leaving. | Observation-verified. (The 2026-07-18 hardening run fixed countdown-driven reshuffle; this leave/return reshuffle is separate.) |
| U14 | polish · UX | Review | Final review screen shows two "Back to dashboard" buttons (top + bottom); review offers no translation expander (German-only) though it's a learning context. | Observation-verified. |
| U15 | ~~polish · UX~~ **superseded** | Practice | Translated options are numbered 1–4 but the German answer cards are unnumbered — mapping requires counting. | Observation-verified. **Superseded 2026-07-20 by ticket #31**: the incumbent removes the need to match the two lists at all by rendering each translation inline under its own option, which deletes the numbered `<ol>` this finding was about. Do not implement the numbering. |

**Overall:** from a UX standpoint this is ready for a first (beta) deploy. Core
loop is solid, copy/layout/empty-states are above typical v1, nothing observed is
a blocker. The gap to a *good* first impression is the motivational layer
(dashboard metrics: U3/U11) plus one data-loss-*feeling* flaw (U1).

---

## 3. Combined recommendations for first deployment

Merged and ranked from both streams. Split into already-tracked (reference only),
new product gaps, and new UX fixes. Each new item is concrete enough to become a
ticket — but tickets are the product owner's to cut, not written here.

### (a) Already tracked — reference, do not duplicate
- **Deploy #2** (Lightsail) — owner-deferred; the true blocker. Nothing below
  reaches a real user until this lands. Deploy runbook must `npm run build` in
  `webapp/` before `docker compose up`; gate/drop the unauthenticated
  `GET /api/questions/{id}` (leaks `correct_index`) — both per `HANDOFF.md`.
- **2026-07-18 hardening-run leftovers** — the still-open lower-priority findings
  (dashboard/reminder efficiency, exam-review N+1, `GET /api/exam/state` rebuild,
  timeout-card parity for Mini-App-started exams, Settings' hardcoded
  Bundesland/translation lists, bare `int()` casts, feedback ForceReply matcher).
  Listed in `HANDOFF.md`; not re-scoped here.
- **Parked #23 (topic taxonomy) / #24 (habit loop)** — owner-gated. U5's null
  `topic` is downstream of #23; don't pull it forward as a separate fix.

### (b) New product gaps (competitor stream)
1. **Arabic support** — or at minimum a committed plan/date. Highest-value content
   gap; self-identified in the design doc (~28% of 2024 naturalizations); the
   content pipeline (`pipelines/`) already produces per-language text, so this is
   a generation + i18n-wiring job, not new architecture.
2. **Manual bookmark / pin** on a question — even a single "pin" without full
   tagging. Cheapest way to close the most universal competitor feature we lack;
   complements SRS. **No longer post-deploy — ticketed as #32** (2026-07-20).
3. **Keyword search** across the question bank — lower priority; matters for recall
   ("where was that question about X").
4. **Text-to-speech** — lowest priority; nice-to-have for low-literacy users, not
   exam-relevant (written test).

### (c) New UX fixes (click-through stream)
5. **Exam-result entry point (U1)** — surface `last_result` (already returned by
   the API) as a "Last exam: 13/33" card on the dashboard (or a link on the exam
   framing screen) that reopens the result + review. Frontend-only; highest
   UX-per-effort item.
6. **Cap immediate practice repetition (U2)** — after a wrong answer, delay the
   re-serve by a few questions instead of serving it next. Touches the
   `srs.py` reset / `practice_selection.py` interleave; needs a small "don't
   re-serve within N" guard so a fresh user's just-failed bucket can't dominate a
   session.
7. **Fix the Mastery widget (U3)** — make the bar and the label express the same
   thing, or relabel the count honestly ("Seen 91/310") and give the accuracy bar
   its own label. A user who failed three exams should not read "Mastery 91/310".
8. **Humanize Readiness at the low end (U11)** — below a floor, show "Too early to
   tell — keep practicing" instead of "0% chance of passing", and make the unlock
   yield a meaningful non-zero first value.
9. **Minor / polish cluster (one copy-and-consistency pass):** show question text
   on the exam-result weakest list + rename "Weakest topics" → "Weakest questions"
   (U5); fix "1 days" / "1 Tage" (U4, `i18n.ts:102/168`); disambiguate "Due for
   review" vs. "Questions to review" in EN (U8); add a back control to the exam
   framing screen (U6); add a practice session summary on Stop (U7); Bundesland-
   change confirmation (U9); optimistic UI on settings controls (U10); dedupe the
   image-question text (U12); stop reshuffling options on exam resume (U13); dedupe
   the double "Back to dashboard" and consider a translation expander in review
   (U14). ~~number the German answer cards to match translated options (U15)~~ —
   superseded by ticket #31, removed from the #30 cluster.

### Accept, don't fight (platform-structural)
- **Offline** is out of reach as architected (bot needs Telegram; Mini App is a
  hosted web view). Not a backlog item — an accepted tradeoff; say so if asked.
- **Reminders** ride Telegram's own delivery (no OS-notification permission to
  negotiate) — a wash-or-better vs. competitor OS push. No action.

---

## 4. Corrections applied during verification

The raw scratchpad reports differ from this doc in two places; future readers
should trust this doc:

- **A — dark mode (comparative report).** The raw report's matrix marked dark
  mode "not addressed / documentation gap". Verified wrong: dark mode is
  **Have** — `applyTelegramTheme()` in `webapp/src/telegram.ts` maps the host
  Telegram theme onto `--tg-theme-*` variables; the app inherits dark. Matrix
  corrected in §1.
- **B — ephemeral exam result (UX report, its top issue).** The observed
  behavior is real (U1), but the raw report implied a backend/persistence gap.
  Verified: `GET /api/exam/state` already returns `last_result` on every call and
  the review endpoint stays live; the result "disappears" only because
  `ExamScreen`'s mount effect (`webapp/src/components/ExamScreen.tsx:73–86`)
  deliberately shows the framing screen. Root cause is frontend-only and the fix
  is a UI entry point (rec. 5), not backend work.

- **C — wrong storefront for the iOS leader (competitor stream), 2026-07-20.**
  The original pass fetched app `1192572714` from the **US** App Store, where a
  German-market app has almost no ratings, and recorded it as "Leben in
  Deutschland (Mihran Dovlatyan), 676 ratings, 4.9★, iOS". Rating counts are
  per-storefront: on the **DE** storefront it is **"Leben in DE", 42,301
  ratings, 4.8★, #29 free in Education**, and it also ships on Android. The
  ~60× undercount is what produced the section's original "no single dominant
  app exists" framing and caused the app to be ranked second behind Adalbero.
  Both the table row and that framing are corrected in §1. The Play install
  count could not be retrieved (Google Play blocks automated fetch) and is
  still unverified. Downstream: the learning-flow subsection in §1 (new) and
  tickets #31/#32/#33.

Other UX code anchors (U2–U5) were added by the coordinator's verification pass
against source; the remaining findings were observation-verified from screenshots
and carried at their reported severities.
