# Einbürgerungstest Trainer — Design

**Date:** 2026-07-04
**Status:** Approved (brainstorming complete)

## 1. Product summary

A trainer for the German naturalization test (Einbürgerungstest), delivered as a **Telegram bot + Telegram Mini App**, with the Mini App built web-first so the same frontend also runs as a **standalone website**. iOS is a possible later channel on the same backend, not part of v1.

**Content source:** the official BAMF question catalog (verified official: https://oet.bamf.de/ords/oetut/f?p=514:1:0) — 300 nationwide questions + 10 per Bundesland × 16 = 460 total. The real exam draws 33 questions (17 to pass, 60 minutes). Some questions are image-based (federal eagle, ballot papers) — images are first-class content.

**Differentiators vs existing apps** (competitors already ship translations, so translations alone don't win):
1. AI explanations for every question in the user's language — instant and free (pre-generated).
2. Live AI tutor for follow-up questions (freemium).
3. Real spaced repetition, not just "repeat wrong answers".
4. Distribution where the audience already is: Telegram communities of RU/UA/TR/AR-speaking migrants.

## 2. Key decisions (with rationale)

| Decision | Choice | Why |
|---|---|---|
| Platform | TG bot + Mini App, web-first frontend (A+B) | Distribution to target demographics via Telegram; same React app redeploys as standalone site with Stripe; iOS deferred |
| v1 languages | DE (always) + EN, RU, TR | User choice. Architecture makes adding a language a pipeline run + review (AR and UK are the top candidates, per naturalization stats: Syrians ~28% of 2024 naturalizations, Ukrainian demand rising) |
| Backend | Python: aiogram (bot) + FastAPI (API), single service | User preference; bot webhook and REST API are routes on one app sharing the quiz engine |
| Frontend | React + Vite, one bundle for Mini App and standalone web | One codebase, two channels |
| Database | Postgres (in Docker on the app box for v1) | Evolving analytical queries (SRS due-lists, per-question difficulty, readiness score) are SQL-natural; DynamoDB was considered and rejected — access-pattern lock-in, AWS lock-in, no cost advantage at this scale. Move to RDS only when revenue justifies |
| Hosting | AWS Lightsail 2GB, Docker Compose (app + Postgres + Caddy) | ~$10–12/mo all-in; Telegram webhook load is trivial (even 1k DAU ≈ 0.4 req/s avg); upgrade path: RDS + bigger instance, nothing architectural |
| LLM access | OpenRouter (prepaid credits = hard cost ceiling) | Model-agnostic; per-language routing; cross-family fallback via native `models` array |
| Live-chat models | Config map per language. Starting point: `deepseek/deepseek-v4-flash` ($0.09/$0.18 per 1M) for DE/EN/RU; `google/gemini-3.1-flash-lite` ($0.25/$1.50) for TR (and later AR) | DeepSeek is cheapest but EN/ZH-centric; Google has the strongest cheap-model TR/AR floor. Cross-family fallback beats intra-family (flash→pro) because family-level language weaknesses correlate. Week-1 eval (20 questions × candidate models × language, judge + native speaker) picks final routing |
| Pre-generation model | Premium model (one-time, ~$10–20 total) | The 1,840 pre-generated texts are served to every user forever; quality is bought once, not gambled per-request |
| Monetization | Freemium. Free: full question bank, translations, pre-generated explanations, capped live tutor (~5/day). Premium (~€4/mo): unlimited tutor + full stats. Rails: Telegram Stars in TG, Stripe on web | Test costs €25, prep lasts weeks → capped willingness to pay, churn by design; volume product. Stars payout is TON crypto (accepted hassle); Stripe margins ~2-3% |
| Prompt-injection posture | v1: zero free text to LLM ("Explain" button serves pre-generated content only). v1.5: free-text follow-ups with guardrails | Stakes are low (no tools, no sensitive context); real risk is cost abuse → caps + prepaid ceiling |

## 3. Scope

### v1
- Bot: onboarding (UI language → translation language → Bundesland), practice mode with SRS, exam simulation (33 q / 60 min / pass 17), pre-generated explanations via "Why?" button, compact `/stats`, opt-in daily reminder, `/delete_me`.
- Mini App: dashboard (readiness score, streak, due reviews, per-topic mastery), practice + exam with images/timer, settings.
- Content pipeline: BAMF ingestion → validated JSON in `content/` → Postgres; translation + explanation generation scripts.
- Free tier only; no payments yet. AI = pre-generated only (no live LLM in the user path).

### v1.5
- Live tutor follow-up chat (guarded, capped free tier).
- Premium: Telegram Stars subscription.
- Standalone web deployment + Telegram Login + Stripe.

### v2 / later
- Arabic + Ukrainian (pipeline run + native review).
- iOS thin client if the product proves out.
- Marketing/SEO landing content.

### Out of scope
- German language test (B1) prep — different product.
- User-generated content, social features beyond result sharing.
- Android native app (Telegram + web cover it).

## 4. Architecture

```
german_test_bot/
├── backend/
│   ├── bot/          # aiogram handlers, mounted as webhook route
│   ├── api/          # FastAPI REST for Mini App / web
│   └── core/         # quiz engine, SRS scheduler, LLM client, payments
├── webapp/           # React + Vite — TG Mini App AND standalone site
├── content/          # versioned JSON: questions, images, translations, explanations
├── pipelines/        # ingestion, translation, explanation generation, eval
└── docs/
```

- **One process** (uvicorn): FastAPI app with the aiogram webhook mounted at `/tg/webhook` (secret token checked) and REST under `/api/`. Bot and Mini App call the same `core/` functions — identical behavior across surfaces.
- **Dev mode:** bot runs long-polling locally (no public URL); prod uses webhook. Same handlers.
- **Auth:** Mini App — Telegram `initData` HMAC validation. Standalone web — Telegram Login widget (links the same account); email magic link only if later needed.
- **Content pipeline:** ingest official catalog (BAMF's published question PDF preferred; the ORDS portal as fallback source), including images → validated JSON committed to `content/` (catalog updates become reviewable diffs, tracked by `catalog_version`) → loaded into Postgres on deploy.
- **LLM client:** OpenRouter; per-language model map + fallback array in config; 10s timeout; per-user daily quota and global prepaid ceiling enforced server-side.
- **Deploy:** Docker Compose on Lightsail (app, Postgres, Caddy for TLS + static webapp). Nightly `pg_dump` to S3.

## 5. Data model (Postgres)

Content:
- `questions` — catalog number, scope (`general` | Bundesland code), text_de, options JSONB (4), correct_option, topic, image_path, catalog_version.
- `question_translations` — (question_id, lang) → text, options JSONB. New language = new rows, no migration.
- `explanations` — (question_id, lang) → text, model, catalog_version.

Users & learning:
- `users` — tg_user_id, ui_lang, translation_lang, bundesland, premium status/until, ai_quota_used/reset_at, reminder_time (nullable = opt-out), timestamps.
- `srs_state` — (user_id, question_id) → interval_days, ease, due_at, correct_streak, lapses.
- `attempts` — user_id, question_id, mode, chosen_option, is_correct, answered_at.
- `exam_sessions` — user_id, bundesland, question_ids JSONB, answers JSONB, score, passed, started/finished_at.

Money & AI:
- `tutor_messages` — user_id, question_id, role, content, model, token counts, created_at (cost audit).
- `payments` — user_id, provider (`stars`|`stripe`), amount, status, external_event_id (idempotency), created_at; plus subscription state (provider, current_period_end).

## 6. UX flows

### Bot
- `/start`: three inline-button steps (UI language → translation language → Bundesland) → first question.
- Practice message: German text; translation inside an expandable blockquote; options numbered in body; buttons `[1][2][3][4]` / `[💡 Explain] [⏹ Stop]`. Image questions send the photo.
- On answer: message edits in place (✅/❌, correct option marked), SRS updated → `[💡 Why?] [➡️ Next]`. "Why?" = pre-generated explanation in the user's language (v1.5 adds "Ask follow-up").
- `/exam`: 33 questions, 60-min timer, feedback only at the end → result card (score, pass/fail, weakest topics, share button — sharing into group chats is the growth loop).
- `/stats`: compact text + "Open dashboard" → Mini App.
- Daily reminder (opt-in), batched under Telegram's ~30 msg/s broadcast limit with jitter.
- `/language`, `/land`, `/premium`, `/delete_me`.

### Mini App / web
- Dashboard: readiness score (estimated pass probability), streak, due count, per-topic mastery bars, weakest questions.
- Practice/exam over REST: images, progress bar, exam timer.
- Settings: languages, Bundesland, reminder, premium/paywall.
- Standalone site adds: landing page, Telegram Login, Stripe checkout.

### SRS
SM-2-lite: unseen questions interleaved with due reviews; correct → interval grows by ease factor; wrong → interval resets, ease drops (floored). Readiness score = f(mastery coverage over the user's 310-question pool, recent accuracy).

## 7. LLM strategy

Two tiers:
1. **Pre-generated explanations** (v1, free, zero marginal cost): one per (question × language) ≈ 1,840 texts, premium model, one-time ~$10–20, native-speaker spot-check for TR (and AR later). Served from Postgres.
2. **Live tutor** (v1.5, freemium): context = current question + options + correct answer + pre-generated explanation only. Cheap model via per-language routing (see §2). ~$0.13–1.50 per 1,000 queries.

Guardrails (v1.5): system prompt limits discussion to the current question; input ≤ 500 chars; output ≤ 400 tokens; no tools; per-user daily cap; global prepaid-credit ceiling; cross-family fallback on timeout/error; on total failure serve the pre-generated explanation — **the quiz flow never blocks on an LLM**.

Model eval (week 1): 20 sample questions × candidate models (deepseek-v4-flash, qwen3.6-35b-a3b / qwen3.7-plus, gemma-4-26b-a4b-it, gemini-3.1-flash-lite) × TR first; scored by a strong judge model + native speaker; winner written into the routing config.

## 8. Costs (monthly, v1 scale)

| Item | Cost |
|---|---|
| Lightsail 2GB + Route 53 | ~$11 |
| Domain | ~$12/yr |
| LLM live tutor (10k queries) | ~$1–15 depending on routing |
| One-time: pre-generation | ~$10–20 |
| One-time: translations | ~$2–5 |

## 9. Error handling

- **LLM:** timeout 10s → fallback model (cross-family) → pre-generated explanation. Quota checks server-side before every call.
- **Telegram:** aiogram flood-control handling (429 `retry_after`); webhook retries by Telegram cover downtime; reminders batched + jittered.
- **Payments:** idempotent webhooks via stored external event IDs; Stars `pre_checkout` answered < 10s.
- **Data:** nightly `pg_dump` → S3; content is reproducible from `content/` in git.

## 10. Testing

- **Content tests (CI, highest value):** 300 general + 160 state questions; exactly 4 options, exactly 1 correct each; a translation and an explanation exist per (question × language); image files resolve.
- **Unit:** SRS math (growth, reset, floors, due queries), exam scoring, quota logic.
- **API:** FastAPI TestClient; `initData` HMAC validation against known-good vectors.
- **Bot:** aiogram handlers with mocked Bot API (onboarding, answer, explain, exam).
- **Frontend:** Vitest units + one Playwright smoke (practice + exam).
- **Manual pre-release:** full run-through per language on a real Telegram account.

## 11. Legal

- Privacy policy; minimal PII (Telegram user ID only); `/delete_me` erasure (GDPR).
- Impressum on the standalone site (German law).
- Disclaimer: translations and explanations are unofficial study aids; the real test is German-only.
- BAMF catalog used with source attribution (standard practice across competitor apps).

## 12. Open questions (deferred, non-blocking)

- Product name and bot handle.
- Exact premium price point (~€4/mo hypothesis; validate against Stars pricing tiers).
- Whether the week-1 model eval changes the default TR routing.
- When to add AR/UK (trigger: user requests or community traction).
