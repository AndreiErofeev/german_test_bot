# Competitor research — bot + Mini App (2026-07-19)

@GermanoidBot vs. the "Leben in Deutschland" app field. Competitor claims come
from live store listings and sites, fetched on 2026-07-19 and 2026-07-20 (URLs
inline). Our own status is updated to 2026-10-15.

The UX click-through of the same pass is done or moved to GitHub issues (#17,
#18). Its findings table is in git history.

## Competitor analysis

### Apps examined

The name is generic — 15–20 similarly-named apps from unrelated developers — but
**two clear volume leaders exist**. Rating counts are per storefront: size a
German-market app on the DE App Store, not the US one (an earlier pass did that
and undercounted the iOS leader about 60×).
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

**Have** = built (status 2026-10-15). **Partial** = designed/weaker.
**Missing** = not in scope. "local #N" = a done local ticket (git history).

| Feature | Competitors | Us | Note |
|---|---|---|---|
| Catalog size | 310 (300 + 10/state), all apps | **Have — 460** (300 + 160 = 10×16 states) | We hold every state's slice, not one. |
| Practice + "repeat wrong" bucket | Yes, all | **Have** | |
| **Real SRS (SM-2 intervals/ease)** | **Not found in any listing** — only flat "wrong answers" buckets | **Have** — `srs_state` (interval/ease/due/streak/lapses) | Genuine, verifiable gap on their side. Differentiator. |
| Mock exam (33 Q / timed) | Yes, all | **Have** — 33 Q / 60 min / pass 17 / result + review | |
| Post-exam review w/ explanations | Unverified in any listing | **Have** | |
| Stats / progress | Yes (Adalbero, Dovlatyan, Migrando) | **Have** — readiness score, streak, due count, per-topic mastery, weakest questions | Ours reads as a dashboard, not a tally. |
| Per-topic mastery breakdown | Unverified | **Have (basic)** — coarse; formal taxonomy is parked (GitHub #15) | |
| **Manual bookmark / pin / tag** | Yes — Adalbero, Migrando, TuesdayCoding | **Have** — manual marks + auto-mark settings (local #32) | Complements SRS. |
| **Keyword search** | Yes — Adalbero, TuesdayCoding | **Missing** | Minor day-to-day, matters for "where was that Grundgesetz question". |
| Translations (# languages) | **Dovlatyan ~12 (verified 2026-07-20)** incl. AR (Syrian + Iraqi), FA, UK, PL, RO, IT, SQ; TuesdayCoding EN+DE; Adalbero present, count unverified | **Partial — 4** (DE + EN/RU/TR) | AR deferred to v2 despite being top-need (see gaps). |
| **Browse the full catalog (position + prev/next)** | **Yes — the leader's *primary* mode** (`55 von 310`, persistent answer state) | **Have** — browse mode (local #33) | Added 2026-07-20; missed by the original capability-only pass. |
| **Inline (non-collapsed) translation per option** | Yes — Dovlatyan, always-on under every line | **Have** — inline under each option (local #31) | Most-used interaction for this audience. |
| Per-question AI explanation + mnemonic, per-language, free | Migrando (lawyer-written, not AI, not per-lang); TuesdayCoding (explanations); others none | **Have** — ~1,840 pre-generated texts, free "Why?" | Explanations exist elsewhere; the per-language AI + mnemonic + free/unlimited combo is unmatched in what we found. |
| Live AI tutor / follow-up chat | Not found anywhere | **Partial — designed, unbuilt** (v1.5) | |
| Image questions | Presumed (full catalog), unverified | **Have** — first-class | |
| **Text-to-speech** | Adalbero reads questions aloud | **Missing** | Low priority — written exam. |
| Reminders | TuesdayCoding daily; others unverified | **Have** — opt-in daily, via Telegram message | |
| **Dark mode** | Dovlatyan yes; Adalbero since v1.15.0 (Feb 2026) | **Have** | Mini App inherits the host Telegram theme incl. dark: `applyTelegramTheme()` in `webapp/src/telegram.ts` maps `themeParams` onto `--tg-theme-*` CSS variables. |
| Offline | Native apps ship offline catalogs | **Missing, structural** | Bot needs Telegram; Mini App is a hosted web view. Accepted platform tradeoff, not a backlog item. |
| Chat-native practice UX | N/A (all are standard quiz UIs) | **Have — structural differentiator** | Practice is a Telegram chat thread. |
| Price / ads | Mixed (free+ads / IAP / sub) | **Partial** — v1 fully free, no payments built; freemium designed for v1.5 | |

### Learning-flow comparison vs. "Leben in DE" (added 2026-07-20)

**Status 2026-10-15:** all three gaps below are closed (local #33, #31, #32).
The text describes the state on 2026-07-20.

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
   `55 von 310` is an honest coverage signal. → done (local #33).
2. **Inline translation beats our expander.** They render the translation as
   secondary text under the stem *and* under every option, always on. We hide it
   behind `<details>` and number the translated options separately, so mapping
   one back to its German card means counting. This is the most-used interaction
   in the product for this audience. → done (local #31).
3. **Their review set is transparent and user-editable; our SRS is neither.**
   Manual `Markieren`/`Entmarkieren` per question, plus two settings toggles
   (auto-mark wrong, auto-unmark once correct) and a first-run prompt offering
   auto-marking. Their user always knows what is queued and why, and can remove
   it. Our SRS is better pedagogy but invisible and uncontrollable: a repeated
   question only reads as *broken* when you have no model of, and no lever on,
   the queue. → done (local #32; complements local #27, which caps immediate
   repeats).

**Checked and already fine:** the exam result screen. Theirs shows a verdict plus
the stated threshold; our `ExamScreen` already renders `✅ Bestanden`/`❌ Nicht
bestanden` and `Bestehensgrenze: 17/33`. No work needed; the low-end readiness
problem is on the dashboard (GitHub #17).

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
release note adds Albanian. This upgrades gap 1 below from "self-identified" to
"the market leader ships both Arabic dialects, Farsi and Ukrainian, and
advertises the flag row as a headline feature."

### Gap analysis (ranked by test-prep impact)

1. **Arabic missing despite being the top-need language by our own numbers.** The
   design doc cites Syrian nationals at ~28% of 2024 naturalizations as the
   rationale for prioritizing AR/UK — yet v1 ships DE+EN+RU+TR, AR deferred to v2.
   **The market leader ships ~12 translation languages including both Arabic
   dialects, Farsi and Ukrainian, and advertises the flag row as a headline
   feature** (verified 2026-07-20). Most defensible content gap; self-identified
   and now externally confirmed.
2. **No keyword search.** Two of four competitors offer it. Minor.
3. **Live AI tutor + premium** — designed, unbuilt (v1.5).
4. **No TTS** — Adalbero's 500K app reads aloud; low priority for a written exam.
5. **Offline** — structurally out of reach; accepted platform tradeoff.

Closed since 2026-07-19: deploy (prod live 2026-10-02), manual marks (local
#32), browse mode (local #33), inline translation (local #31).

### Our differentiators

Real SRS (no competitor listing describes interval scheduling); free/unlimited
per-language AI explanation **+** mnemonic per question; planned live AI tutor
(nobody offers conversational Q&A); readiness score (est. pass probability)
instead of raw percent-correct; Telegram-native distribution + UX (practice in a
chat the user already has open, reminders as messages with no OS-permission
prompt, share-to-group growth loop); full 160-question state coverage; GDPR
`/delete_me` + live feedback→admin-group bridge.
