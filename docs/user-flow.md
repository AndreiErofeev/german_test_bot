# User flow

What the user can do, when a question is learned, and how readiness is measured. Keep in sync with the code (sources named per section).

## 1. User actions

Sources: `webapp/src/components/`, `backend/bot/handlers/`, `backend/core/exam.py`.

```mermaid
flowchart TD
    S["/start: UI language, translation language, Bundesland"] --> H["Home tab"]
    H --- T["Other tabs<br/>Questions: all 310, search, Seen/Unseen filters, progress circles (read-only)<br/>Saved: bookmarked questions<br/>Settings: language, Land, translations, reminder, auto-mark"]

    H --> P["Practice<br/>feedback and progress circles after each answer<br/>wrong answers auto-saved (setting)<br/>never ends: when nothing is new or due, serves the other questions"]
    H --> D["Reviews due<br/>list, then due-only practice (ends when none is due)"]
    H --> E["Exam<br/>33 questions (30 general + 3 Land)<br/>60 min, no feedback, no circles"]
    E --- EM["Mini App exam: introduction, then Start exam<br/>Previous and Next browse; a tap saves the answer and stays<br/>answers can be changed; option order stays the same<br/>Next on question 33 opens the review screen<br/>Back asks to leave; the timer keeps running<br/>Bot exam: questions in order, no going back"]
    EM --> RV["Mini App review screen<br/>33 rows: number, German preview, answered or Not answered<br/>a tap on a row opens that question<br/>after it, each question shows Back to review<br/>(kept on the device per exam, also after Leave and resume)<br/>Back asks to leave"]
    H --> FB["Send feedback<br/>link under Practice and Exam, also in Settings<br/>Back returns to the tab it was opened from"]

    P --> SRS[("SRS update + practice attempt")]
    D --> SRS
    E -->|"Mini App Submit (asks first when questions are unanswered), bot last answer, or 60 min over"| R{"17 or more correct?<br/>last saved answer counts, unanswered is wrong"}
    R -->|yes| Pass["Passed + missed list"]
    R -->|no| Fail["Failed + missed list"]
    E --> A[("Exam attempts only: no SRS, streak or circle change<br/>not Seen, not explored<br/>one per exam question; a changed answer updates it")]

    SRS --> Stats["Home stats: readiness, due count, streak, explored"]
    A --> Stats

    AD["/admin: only the user in ADMIN_USER_ID, private chat, not in the command menu"] --> AM["Admin menu"]
    AM --> AS["Stats button: one message with usage numbers and a Refresh button"]
    AM --> ADS["Ads button: one toggle per slot (Home banner, Practice banner, Exam result line)<br/>a tap switches that slot only; an empty slot is refused with a reason"]
    ADS --> ASL["Edit slot: set text, link (https only), image (Mini App slots: JPEG, PNG or WebP, max 1 MB)<br/>enable or disable, clear, Preview (sent to the admin only)<br/>bad input is refused with a reason<br/>the input step ends on Cancel, /cancel, any other command (still handled) or opening the overview or a slot screen<br/>replies to other bot prompts are not taken as ad input"]
    ASL -.->|"enabled slots, no restart"| ADV["Users see: Home and Practice banners in the Mini App<br/>ad line under the bot exam result card"]
    AN["Any other user: /admin and admin buttons get no reply, like an unknown command"] -.-> AD
```

Bot commands: `/exam`, `/stats`, `/reminder`, `/language`, `/land`, `/translations`, `/feedback`, `/delete_me`.

Feedback (`/feedback` or the Mini App form) goes to the admin group. The admin's answer arrives in the bot chat; a Reply to it goes back to the admin.

## 2. Question status (progress circles)

Solid arrow = correct, dotted = wrong (resets the streak, ease −0.2, on any day). Only practice answers count. A correct answer adds 1 step only on a new Europe/Berlin calendar day; other correct answers that day change nothing.

Sources: `backend/core/srs.py`, `backend/core/question_status.py`, `backend/core/practice_selection.py`.

```mermaid
flowchart LR
    N(["Not seen ⚪⚪⚪<br/>no practice answer"]) -->|correct| R1
    N -->|wrong| R0
    R0["In progress 🔴⚪⚪<br/>last answer wrong<br/>due now"] -->|correct| R1
    R1["In progress 🟢⚪⚪<br/>streak 1<br/>due at start of next Berlin day"] -->|"correct, later day"| R2
    R2["In progress 🟢🟢⚪<br/>streak 2<br/>due at start of next Berlin day"] -->|"correct, later day"| L
    L(["Learned 🟢🟢🟢<br/>streak 3 or more<br/>due in 3 days"]) -->|"correct, later day: interval × ease"| L
    R1 -. wrong .-> R0
    R2 -. wrong .-> R0
    L -. wrong .-> R0
```

- **Learned** = streak ≥ 3. Correct answers on day 0, 1 and 2 → Learned on day 2.
- A wrong answer resets the day marker: wrong, then correct on the same day → streak 1.
- Home practice: 1 question in 4 is new, the rest are the most overdue reviews. When nothing is new or due: lowest streak first (🔴, 1, 2), then Learned with the oldest review first. Never the question just answered (except in a 1-question pool). So Home practice never ends while the pool has questions.

## 3. Readiness

Sources: `backend/core/readiness.py`, `backend/core/dashboard.py`.

```mermaid
flowchart LR
    C["coverage =<br/>questions practised at least once / 310"] --> PF
    Acc["accuracy =<br/>share correct in last 50 answers<br/>(practice + exam)"] --> PF
    PF["p = coverage × accuracy<br/>+ (1 − coverage) × 0.25"] --> RD["readiness =<br/>chance of 17+ correct out of 33<br/>(binomial, n = 33, p)"]
```

- Readiness does not use the learned status or SRS intervals. One practice answer makes a question covered.
- Exam answers count in accuracy, but do not change SRS or coverage.
