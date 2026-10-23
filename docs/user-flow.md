# User flow

What the user can do, when a question is learned, and how readiness is measured. Keep in sync with the code (sources named per section).

## 1. User actions

Sources: `webapp/src/components/`, `backend/bot/handlers/`, `backend/core/`.

### 1.1 Overview

```mermaid
flowchart TD
    S["/start: UI language, translation language, Bundesland"] --> H["Home tab"]
    H --> P["Practice (1.2)"]
    H -->|"Due circle: always<br/>Reviews card: only when the due count is not 0"| D["Reviews due: list, then Review (1.2)<br/>questions with 3 answers today: last, label Tomorrow"]
    H --> E["Exam (1.4)"]
    H --> FB["Write to support<br/>link under Practice and Exam, also in Settings<br/>Back returns to the tab it was opened from"]
    Q["Questions tab<br/>all 310, search, Seen/Unseen filters, progress circles"] --> QD["Question detail (1.2)"]
    SV["Saved tab: saved questions, Practise all N (1.3)"]
    ST["Settings tab<br/>language, Land, translations, reminder<br/>colour, Save on wrong answer, Remove from Saved when learned"]
    P --> Stats["Home stats: readiness, due count, streak, explored, saved count<br/>due count (also reminder, /stats): not the questions with 3 answers today"]
    D --> Stats
    QD --> Stats
    E --> Stats
```

Bot commands: `/exam`, `/stats`, `/reminder`, `/language`, `/land`, `/translations`, `/feedback`, `/delete_me`.

Feedback (`/feedback` or the Mini App form) goes to the admin group. The admin's answer arrives in the bot chat; a Reply to it goes back to the admin.

### 1.2 Practice (as built)

All practice surfaces use one answer path (`POST /api/practice/answer`, or the bot handler). Each answer changes the question status (section 2) and the marks.

Sources: `backend/core/practice_selection.py`, `backend/core/due.py`, `backend/core/marks.py`, `backend/api/routes/practice.py`.

```mermaid
flowchart TD
    HP["Home: Practice<br/>source mixed"] --> PICK
    RD["Reviews due: Review<br/>source due"] --> PICK
    QD["Question detail<br/>from Questions tab or due list<br/>Previous and Next in catalog order"] --> ANS
    PICK{"Pick next question<br/>skip questions with 3 practice answers today"}
    PICK -->|"mixed: every 4th answer, if any unseen"| NEW["Random unseen question"]
    PICK -->|"mixed: other answers"| DUE["Most overdue due question<br/>not the question just answered"]
    PICK -->|"mixed: nothing unseen or due"| ND["Lowest streak first, then Learned<br/>oldest review first"]
    PICK -->|"mixed: every pool question has 3 answers today"| DONE["Done screen: All done"]
    PICK -->|"due: a due question under the limit"| DQ["Most overdue due question"]
    PICK -->|"due: queue empty"| DONE2["Done screen: Reviews cleared"]
    PICK -->|"due: each due question left has 3 answers today"| DONE3["Done screen: That's all for today<br/>the rest comes back tomorrow"]
    NEW --> CARD
    DUE --> CARD
    ND --> CARD
    DQ --> CARD
    CARD["Question card<br/>progress circles, Mark or Unmark button"] --> ANS["User answers"]
    ANS --> W[("Practice attempt + SRS update (section 2)")]
    W --> AM{"Correct?"}
    AM -->|"no, Save on wrong answer on"| MK["Question saved"]
    AM -->|"yes, question is now Learned, Remove from Saved when learned on"| UM["Question removed from Saved"]
    AM -->|"any other case: saved state unchanged"| FBK
    MK --> FBK["Feedback: right option, explanation<br/>new circles, mark state"]
    UM --> FBK
    FBK -->|"Next"| PICK
```

- **Length.** A question gets at most 3 practice answers per Europe/Berlin day (constant in code, no setting). After the 3rd, no practice source serves it until the next Berlin day. Practice answers in Question detail count, but that screen is not blocked. Exam answers do not count. Mixed practice ends (done screen) only when the pool is empty or each pool question has 3 answers today. Due practice ends when each due question has 1 correct answer or 3 answers today. A wrong answer makes the question due now, so it goes to the end of the due queue and comes back in the same session. SRS data does not change. The Home due count, the reminder and `/stats` leave out due questions with 3 answers today. The due list keeps them at the end with the label "Tomorrow"; a tap still opens Question detail. The Review button counts only the other due questions. When every due question has 3 answers today (Home due count 0, so only the Due circle or Back from Question detail leads there), the due list shows "These questions come back tomorrow." and the Practice button (mixed practice) in place of the Review button.
- **Leave.** Back leaves at any time. No session state is kept; each answer is saved at once.
- **Marks.** Save on wrong answer and Remove from Saved when learned are both on by default (Settings). A correct answer does not unsave a question unless it is now Learned (streak 3 or more). The Mark button changes the mark by hand. Marks do not change which question comes next.
- **Exam** does not change marks, SRS, circles or coverage (1.4).

### 1.3 Saved (as built)

Sources: `webapp/src/components/MarkedScreen.tsx`, `backend/api/routes/practice.py` (`source=saved`), `backend/core/marks.py`.

The tab lists the saved questions of the user's pool (`GET /api/questions/list`, rows with `marked`). N is that count, the same set that Practise all N serves.

```mermaid
flowchart TD
    SV["Saved tab<br/>N saved, by you or after a wrong answer<br/>rows like the Questions tab, bookmark icon"] -->|"tap row"| QD["Question detail (1.2)"]
    SV -->|"tap bookmark"| UN["Unsave at once<br/>roll back and show an error on failure<br/>tab count updates"]
    SV -->|"no saved questions"| EMP["Empty state: how questions get saved"]
    SV -->|"button: Practise all N"| PICK{"Next saved question for today"}
    PICK -->|"none left"| DONE["Done screen<br/>Back returns to the Saved tab"]
    PICK --> CARD["Practice card (1.2)"]
    CARD --> ANS[("Practice attempt + SRS update (section 2)")]
    ANS -->|"correct"| OK["Out of today's round<br/>stays saved"]
    ANS -->|"wrong, 1st or 2nd answer today"| AGAIN["Back to the end of the queue<br/>stays saved"]
    ANS -->|"wrong, 3rd answer today"| CAP["Out of today's round<br/>stays saved, comes back tomorrow"]
    ANS -->|"question is now Learned and setting on"| LRN["Removed from Saved"]
    OK -->|"Next"| PICK
    AGAIN -->|"Next"| PICK
    CAP -->|"Next"| PICK
    LRN -->|"Next"| PICK
```

- **Today's round** = saved questions with no correct practice answer today and fewer than 3 practice answers today (Europe/Berlin day). No session state: leave and come back the same day, and the round continues.
- **Order:** least recently answered first. A question that was just answered wrong goes to the end of the queue.
- **Circles** change as in section 2: at most 1 step per day, so one round cannot make a question Learned.
- **Marks (all practice surfaces, bot too):**
  - The user can save or unsave a question at any time.
  - Setting "Save on wrong answer" (default on): a wrong answer saves the question. No change.
  - Setting "Remove from Saved when learned" (default on): an answer that leaves the question Learned unsaves it. It replaces "auto-unmark on correct", which is removed.
- **3 answers per question per day** applies to all practice, not only Saved (as built, 1.2).

### 1.4 Exam

The exam is separate from practice. It does not change marks, SRS, progress circles, Seen or coverage. Exam answers count only in accuracy (section 3).

Sources: `backend/core/exam.py`, `webapp/src/components/Exam*.tsx`, `backend/bot/handlers/exam.py`.

```mermaid
flowchart TD
    E["Exam<br/>33 questions (30 general + 3 Land)<br/>60 min, no feedback, no circles"] --- EM["Mini App exam: introduction, then Start exam<br/>Previous and Next browse; a tap saves the answer and stays<br/>answers can be changed; option order stays the same<br/>Next on question 33 opens the review screen<br/>Back asks to leave; the timer keeps running<br/>Bot exam: questions in order, no going back"]
    EM --> RV["Mini App review screen<br/>33 rows: number, German preview, answered or Not answered<br/>a tap on a row opens that question<br/>after it, each question shows Back to review<br/>(kept on the device per exam, also after Leave and resume)<br/>Back asks to leave"]
    E -->|"Mini App Submit (asks first when questions are unanswered), bot last answer, or 60 min over"| R{"17 or more correct?<br/>last saved answer counts, unanswered is wrong"}
    R -->|yes| Pass["Passed + missed list"]
    R -->|no| Fail["Failed + missed list"]
    E --> A[("Exam attempts only<br/>one per exam question; a changed answer updates it")]
```

### 1.5 Admin

```mermaid
flowchart TD
    AD["/admin: only the user in ADMIN_USER_ID, private chat, not in the command menu"] --> AM["Admin menu"]
    AM --> AS["Stats button: one message with usage numbers and a Refresh button"]
    AM --> ADS["Ads button: one toggle per slot (Home banner, Practice banner, Exam result line)<br/>a tap switches that slot only; an empty slot is refused with a reason"]
    ADS --> ASL["Edit slot: set text, link (https only), image (Mini App slots: JPEG, PNG or WebP, max 1 MB)<br/>enable or disable, clear, Preview (sent to the admin only)<br/>bad input is refused with a reason<br/>the input step ends on Cancel, /cancel, any other command (still handled) or opening the overview or a slot screen<br/>replies to other bot prompts are not taken as ad input"]
    ASL -.->|"enabled slots, no restart"| ADV["Users see: Home and Practice banners in the Mini App<br/>ad line under the bot exam result card"]
    AN["Any other user: /admin and admin buttons get no reply, like an unknown command"] -.-> AD
```

## 2. Question status (progress circles)

Solid arrow = correct, dotted = wrong (resets the streak, ease −0.2, on any day). Only practice answers count (1.2), not exam answers. A correct answer adds 1 step only on a new Europe/Berlin calendar day; other correct answers that day change nothing.

Sources: `backend/core/srs.py`, `backend/core/question_status.py`, `backend/core/practice_selection.py`.

```mermaid
flowchart LR
    N["Not seen ⚪⚪⚪<br/>no practice answer"] -->|"correct"| R1
    N -.->|"wrong"| R0
    R0["In progress 🔴⚪⚪<br/>last answer wrong<br/>due now"] -->|"correct"| R1
    R1["In progress 🟢⚪⚪<br/>streak 1<br/>due at start of next Berlin day"] -->|"correct, later day"| R2
    R2["In progress 🟢🟢⚪<br/>streak 2<br/>due at start of next Berlin day"] -->|"correct, later day"| L
    L["Learned 🟢🟢🟢<br/>streak 3 or more<br/>due in 3 days, then interval × ease<br/>after each correct answer on a later day"]
    R1 -.->|"wrong"| R0
    R2 -.->|"wrong"| R0
    L -.->|"wrong"| R0
```

- **Learned** = streak ≥ 3. Correct answers on day 0, 1 and 2 → Learned on day 2.
- A wrong answer resets the day marker: wrong, then correct on the same day → streak 1.
- Home practice: 1 question in 4 is new, the rest are the most overdue reviews. When nothing is new or due: lowest streak first (🔴, 1, 2), then Learned with the oldest review first. No question with 3 practice answers today (1.2). The question just answered comes back only when nothing else is left. So Home practice ends only when the pool is empty or each pool question has 3 answers today.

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
