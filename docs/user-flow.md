# User flow

What the user can do, when a question is learned, and how readiness is measured. Keep in sync with the code (sources named per section).

## 1. User actions

Sources: `webapp/src/components/`, `backend/bot/handlers/`, `backend/core/exam.py`.

```mermaid
flowchart TD
    S["/start: UI language, translation language, Bundesland"] --> H["Home tab"]
    H --- T["Other tabs<br/>Questions: all 310, search, filters, status dots (read-only)<br/>Saved: bookmarked questions<br/>Settings: language, Land, translations, reminder, auto-mark"]

    H --> P["Practice<br/>feedback after each answer<br/>wrong answers auto-saved (setting)"]
    H --> D["Reviews due<br/>list, then due-only practice"]
    H --> E["Exam<br/>33 questions (30 general + 3 Land)<br/>60 min, no feedback"]

    P --> SRS[("SRS update + attempt")]
    D --> SRS
    E --> R{"17 or more correct?"}
    R -->|yes| Pass["Passed + missed list"]
    R -->|no| Fail["Failed + missed list"]
    E --> A[("Attempts only, no SRS update")]

    SRS --> Stats["Home stats: readiness, due count, streak"]
    A --> Stats
```

Bot commands: `/exam`, `/stats`, `/reminder`, `/language`, `/land`, `/translations`, `/feedback`, `/delete_me`.

## 2. Question status (SM-2-lite)

Solid arrow = correct, dotted = wrong (resets the streak, ease −0.2).

Sources: `backend/core/srs.py`, `backend/core/question_status.py`, `backend/core/practice_selection.py`.

```mermaid
flowchart LR
    N(["Not seen"]) -->|correct| R1
    N -->|wrong| R0
    R0["In progress<br/>0 correct in a row<br/>due now"] -->|correct| R1
    R1["In progress<br/>1 correct in a row<br/>due in 1 day"] -->|correct| R2
    R2["In progress<br/>2 correct in a row<br/>due in 6 days"] -->|correct| L
    L(["Learned<br/>3+ correct in a row<br/>due in 15+ days"]) -->|"correct: interval × ease"| L
    R1 -. wrong .-> R0
    R2 -. wrong .-> R0
    L -. wrong .-> R0
```

- **Learned** = last answer correct and interval ≥ 7 days → 3 correct answers in a row. Practice shows a seen question again only when due, so this takes at least about 7 days (day 0, 1, 7). Also 3 at the ease floor 1.3 (6 × 1.3 ≈ 8 days).
- Practice: 1 question in 4 is new, the rest are the most overdue reviews.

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
