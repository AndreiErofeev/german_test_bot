import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError, fetchExamState, finishExam, startExam, submitExamAnswer } from "../api";
import { formatCountdown, msUntil } from "../countdown";
import { hasReachedReview, markReviewReached } from "../examReviewFlag";
import { scopeLabel, stringsFor } from "../i18n";
import type { ExamActiveState, ExamResultPayload } from "../types";
import { ExamOverview } from "./ExamOverview";
import { ExamProgress } from "./ExamProgress";
import { ExamReview } from "./ExamReview";
import { OptionList } from "./OptionList";
import { QuestionCard } from "./QuestionCard";
import { useBackButton } from "../useBackButton";

type ExamScreenState =
  | { status: "loading" }
  | { status: "framing"; lastResult: ExamResultPayload | null }
  // `index`: the question on screen, which Previous/Next move freely.
  // `onReview`: the review screen (after question 33) is on screen instead.
  // `reviewReached`: the user has seen it (also before a Leave, on this
  // device); questions then offer Back to review.
  | { status: "active"; data: ExamActiveState; index: number; onReview: boolean; reviewReached: boolean }
  | { status: "result"; result: ExamResultPayload }
  | { status: "onboarding_required" }
  | { status: "error" };

// Exam lifecycle (issue #11, framing added in #18): on mount, GET /state
// decides where to land - an in-progress session resumes straight in at the
// first unanswered question, otherwise the pre-exam framing renders and POST
// /start only fires on the user's Start tap (never automatically). The
// payload carries all 33 questions, so Previous/Next browse locally. An
// option tap POSTs /answer and stays on the question: the highlight marks
// the saved answer, never correctness. Next on the last question opens the
// review screen; its Submit POSTs /finish, after a confirm when questions
// are unanswered.
// The countdown to `expires_at` is display only; the server's `is_expired`
// is authoritative. A 410 (finished/expired) from /answer or /finish, or the
// local countdown hitting zero, resync via GET /state. The framing keeps
// GET /state's `last_result` (issue #26) so a user who left the result
// screen can reopen it - and its review - without starting a new exam.
// Telegram Back leaves at once, except in an active exam, where it asks
// first; leaving never finishes the exam, so its timer keeps running.
// The exam resumes on a question, never on the review screen.
function activeScreen(data: ExamActiveState): ExamScreenState {
  return {
    status: "active",
    data,
    index: data.current_index,
    onReview: false,
    reviewReached: hasReachedReview(data.session_id),
  };
}

export function ExamScreen({
  initData,
  uiLang,
  onExit,
}: {
  initData: string;
  uiLang: string | null;
  onExit: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<ExamScreenState>({ status: "loading" });
  const [submitting, setSubmitting] = useState(false);
  const [starting, setStarting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [confirmFinish, setConfirmFinish] = useState(false);
  // Leave confirmation: Telegram Back during an active exam asks first.
  const [leaving, setLeaving] = useState(false);
  // The question whose answer failed to save (network or server error).
  const [notSavedIndex, setNotSavedIndex] = useState<number | null>(null);
  const [timeLeftMs, setTimeLeftMs] = useState(0);
  // The review renders on top of the result screen; Telegram's Back button
  // leaves the whole exam flow, not just the review.
  const [reviewing, setReviewing] = useState(false);
  // GET /state at mount is safe to run twice, but the guard is kept anyway
  // (issue #18) to avoid a redundant duplicate fetch under React StrictMode's
  // dev-mode double effect invocation.
  const startedRef = useRef(false);
  // Countdown-zero resync (issue: reshuffle-under-finger fix) fires once per
  // expires_at, not once per tick - a client clock ahead of the server's
  // would otherwise resync at 1 Hz for the whole skew window.
  const zeroSyncRef = useRef<string | null>(null);
  // The answer request in flight, if any: Submit waits for it, so the
  // score uses the answer the user just tapped.
  const pendingAnswerRef = useRef<Promise<unknown> | null>(null);
  // Review list scroll position at a row tap, and the one Back to review
  // restores (null: open the list from the top).
  const listScrollRef = useRef(0);
  const restoreScrollRef = useRef<number | null>(null);

  // One stable handler, so Telegram's button is not re-registered on every
  // answer; it reads the current screen through the ref.
  const backRef = useRef<() => void>(() => {});
  backRef.current = () => {
    if (leaving) setLeaving(false);
    else if (confirmFinish) setConfirmFinish(false);
    else if (state.status === "active") setLeaving(true);
    else onExit();
  };
  const onBack = useCallback(() => backRef.current(), []);
  // The dialogs belong to the active exam: close them when it ends under
  // them (time out, 410 resync, finish), so Back on the result leaves.
  useEffect(() => {
    if (state.status !== "active") {
      setLeaving(false);
      setConfirmFinish(false);
    }
  }, [state.status]);
  const hasNativeBack = useBackButton(onBack);

  // Every view opens from the top (each question, the review list, the
  // result), except the list after Back to review, which opens where the
  // user left it. Before paint, so the old offset never shows.
  const view =
    state.status === "active"
      ? state.onReview
        ? "review"
        : `question-${state.index}`
      : state.status === "result" && reviewing
        ? "mistakes"
        : state.status;
  useLayoutEffect(() => {
    window.scrollTo(0, (view === "review" && restoreScrollRef.current) || 0);
    restoreScrollRef.current = null;
  }, [view]);

  const syncFromServer = useCallback(() => {
    fetchExamState(initData)
      .then((response) => {
        if (response.active) {
          setState(activeScreen(response));
        } else if (response.last_result) {
          setState({ status: "result", result: response.last_result });
        } else {
          setState({ status: "error" });
        }
      })
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;
    fetchExamState(initData)
      .then((response) => {
        if (response.active) {
          setState(activeScreen(response));
        } else {
          setState({ status: "framing", lastResult: response.last_result });
        }
      })
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  function handleStart() {
    setStarting(true);
    startExam(initData)
      .then((data) => {
        setState(activeScreen(data));
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 409) {
          setState({ status: "onboarding_required" });
        } else {
          setState({ status: "error" });
        }
      })
      .finally(() => setStarting(false));
  }

  const expiresAt = state.status === "active" ? state.data.expires_at : null;

  useEffect(() => {
    if (!expiresAt) return;
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    // Once the countdown hits zero, the server is the sole authority on
    // whether the exam is actually over (client clock skew is common on
    // phones). If it says the exam is still active, DON'T apply the
    // response - it would move the user off the question on screen and
    // could drop a selection still in flight. Just check back again in a
    // few seconds instead of resyncing every tick.
    const checkExpiry = () => {
      fetchExamState(initData)
        .then((response) => {
          if (cancelled) return;
          if (response.active) {
            retryTimer = setTimeout(checkExpiry, 5000);
          } else if (response.last_result) {
            setState({ status: "result", result: response.last_result });
          } else {
            setState({ status: "error" });
          }
        })
        .catch(() => {
          if (!cancelled) setState({ status: "error" });
        });
    };

    const tick = () => {
      const remaining = msUntil(expiresAt, new Date());
      setTimeLeftMs(remaining);
      if (remaining <= 0 && zeroSyncRef.current !== expiresAt) {
        zeroSyncRef.current = expiresAt;
        checkExpiry();
      }
    };
    tick();
    const interval = setInterval(tick, 1000);
    return () => {
      cancelled = true;
      clearInterval(interval);
      clearTimeout(retryTimer);
    };
  }, [expiresAt, initData]);

  function handleSelect(index: number, chosenIndex: number) {
    if (state.status !== "active") return;
    const { session_id } = state.data;
    setSubmitting(true);
    setNotSavedIndex(null);
    const request = submitExamAnswer(initData, session_id, index, chosenIndex)
      .then((response) => {
        // Functional update: the user may have moved on meanwhile.
        setState((prev) =>
          prev.status === "active" && prev.data.session_id === response.session_id
            ? { ...prev, data: { ...prev.data, answers: response.answers } }
            : prev,
        );
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 410) {
          syncFromServer();
        } else {
          // Keep the exam; the user taps the answer again.
          setNotSavedIndex(index);
        }
      })
      .finally(() => {
        if (pendingAnswerRef.current === request) pendingAnswerRef.current = null;
        setSubmitting(false);
      });
    pendingAnswerRef.current = request;
  }

  function goTo(index: number) {
    setState((prev) => (prev.status === "active" ? { ...prev, index, onReview: false } : prev));
  }

  function openReview() {
    if (state.status === "active") markReviewReached(state.data.session_id);
    setState((prev) => (prev.status === "active" ? { ...prev, onReview: true, reviewReached: true } : prev));
  }

  function handleFinish() {
    if (state.status !== "active") return;
    setConfirmFinish(false);
    setFinishing(true);
    const { session_id } = state.data;
    const finish = () => finishExam(initData, session_id);
    const pending = pendingAnswerRef.current;
    (pending ? pending.then(finish) : finish())
      .then((result) => setState({ status: "result", result }))
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 410) {
          syncFromServer();
        } else {
          setState({ status: "error" });
        }
      })
      .finally(() => setFinishing(false));
  }

  function content() {
    if (state.status === "loading") {
      return <div className="notice">{strings.loading}</div>;
    }

    if (state.status === "framing") {
      const { lastResult } = state;
      const stats: [number, string][] = [
        [33, strings.examStatQuestions],
        [60, strings.examStatMinutes],
        [17, strings.examStatToPass],
      ];
      return (
        <div className="exam-intro" data-testid="exam-framing">
          <p className="exam-intro__eyebrow">{strings.examFramingTitle}</p>
          <h1 className="exam-intro__title">{strings.examIntroTitle}</h1>
          <div className="exam-intro__stats">
            {stats.map(([value, label]) => (
              <div className="exam-intro__stat" data-testid="exam-intro-stat" key={label}>
                <span className="exam-intro__stat-value">{value}</span>
                <span className="exam-intro__stat-label">{label}</span>
              </div>
            ))}
          </div>
          <ul className="exam-intro__rules">
            {strings.examFramingRules.split("\n").map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
          {/* Disabled while Start is in flight: its resolve would otherwise
              pull the user out of the reopened result (or its review). */}
          {lastResult && (
            <button
              className="btn"
              onClick={() => setState({ status: "result", result: lastResult })}
              disabled={starting}
            >
              {strings.examLastResultButton}
            </button>
          )}
          <button className="btn btn--primary" onClick={handleStart} disabled={starting}>
            {strings.examStartButton}
          </button>
        </div>
      );
    }

    if (state.status === "onboarding_required") {
      return (
        <div className="notice" data-testid="exam-onboarding-required">
          <p className="notice__title">{strings.examOnboardingTitle}</p>
          <p className="notice__body">{strings.examOnboardingBody}</p>
        </div>
      );
    }

    if (state.status === "error") {
      return (
        <div className="notice">
          <p className="notice__title">{strings.genericErrorTitle}</p>
          <p className="notice__body">{strings.genericErrorBody}</p>
        </div>
      );
    }

    if (state.status === "result") {
      const { result } = state;

      if (reviewing) {
        return <ExamReview initData={initData} uiLang={uiLang} />;
      }

      // `weakest` is capped server-side; every question not scored is missed.
      const notListed = result.question_count - result.score - result.weakest.length;
      return (
        <div className="exam-result" data-testid="exam-result">
          <p className="notice__title">{strings.examResultTitle}</p>
          <p className="exam-result__score">
            {result.score}/{result.question_count}
          </p>
          <p className="exam-result__verdict">
            {result.passed ? `✅ ${strings.examPassedLabel}` : `❌ ${strings.examFailedLabel}`}
          </p>
          <p className="exam-result__pass-mark">
            {strings.examPassMarkLabel}: {result.pass_mark}/{result.question_count}
          </p>
          <section className="exam-result__weakest">
            <h2 className="section-title">{strings.examWeakestTitle}</h2>
            {result.weakest.length === 0 ? (
              <p className="weakest__empty">{strings.examWeakestEmpty}</p>
            ) : (
              <ul className="weakest__list">
                {result.weakest.map((item) => (
                  <li className="weakest__item" key={`${item.scope}-${item.catalog_number}`}>
                    {item.topic ?? `${scopeLabel(item.scope, strings)} #${item.catalog_number}`}
                  </li>
                ))}
                {notListed > 0 && (
                  <li className="weakest__item">{strings.examMissedMoreFormat.replace("{count}", String(notListed))}</li>
                )}
              </ul>
            )}
          </section>
          {result.weakest.length > 0 && (
            <button className="btn" onClick={() => setReviewing(true)}>
              {strings.examReviewButton}
            </button>
          )}
        </div>
      );
    }

    const { data, index } = state;
    const total = data.question_count;
    const answered = Object.keys(data.answers).length;
    const unanswered = total - answered;
    const progress = (shownIndex?: number) => (
      <ExamProgress
        index={shownIndex}
        answered={answered}
        total={total}
        timeLeft={formatCountdown(timeLeftMs)}
        strings={strings}
      />
    );
    const submitConfirm = confirmFinish && (
      <ConfirmDialog
        body={strings.examSubmitConfirm}
        cancelLabel={strings.examNoButton}
        confirmLabel={strings.examYesButton}
        onCancel={() => setConfirmFinish(false)}
        onConfirm={handleFinish}
      />
    );

    if (state.onReview) {
      return (
        <div className="exam-screen">
          {progress()}
          <ExamOverview
            data={data}
            notSavedIndex={notSavedIndex}
            strings={strings}
            submitDisabled={finishing || submitting}
            onSubmit={() => (unanswered > 0 ? setConfirmFinish(true) : handleFinish())}
            onOpen={(i) => {
              listScrollRef.current = window.scrollY;
              goTo(i);
            }}
          />
          {submitConfirm}
        </div>
      );
    }

    const question = data.questions[index];
    const saved = data.answers[String(index)];
    const isLast = index === total - 1;
    return (
      <div className="exam-screen">
        {progress(index)}
        <QuestionCard question={question} />
        <OptionList
          options={question.options}
          disabled={submitting || finishing}
          onSelect={(chosen) => handleSelect(index, chosen)}
          selectedIndex={saved ?? null}
        />
        {notSavedIndex === index ? (
          <p className="exam-screen__note exam-screen__note--error" role="alert">
            {strings.examNotSaved}
          </p>
        ) : saved === undefined ? (
          <p className="exam-screen__note">{strings.examSelectHint}</p>
        ) : (
          <p className="exam-screen__note">{strings.examSavedNote}</p>
        )}
        <div className="exam-nav">
          <button className="btn" onClick={() => goTo(index - 1)} disabled={index === 0}>
            {strings.examPreviousButton}
          </button>
          <button className="btn btn--primary" onClick={() => (isLast ? openReview() : goTo(index + 1))}>
            {strings.nextButton}
          </button>
          {state.reviewReached && (
            <div className="exam-nav__back-to-review">
              <button
                className="btn btn--text"
                onClick={() => {
                  restoreScrollRef.current = listScrollRef.current;
                  openReview();
                }}
              >
                {strings.examBackToReviewButton}
              </button>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <>
      {!hasNativeBack && (
        <button className="btn btn--text flow-back" onClick={onBack}>
          {strings.backButton}
        </button>
      )}
      {content()}
      {leaving && (
        <ConfirmDialog
          title={strings.examLeaveTitle}
          body={strings.examLeaveBody}
          cancelLabel={strings.examKeepButton}
          confirmLabel={strings.examLeaveButton}
          onCancel={() => setLeaving(false)}
          onConfirm={onExit}
        />
      )}
    </>
  );
}

function ConfirmDialog({
  title,
  body,
  cancelLabel,
  confirmLabel,
  onCancel,
  onConfirm,
}: {
  title?: string;
  body: string;
  cancelLabel: string;
  confirmLabel: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="exam-dialog__backdrop">
      <div className="exam-dialog" role="dialog" aria-modal="true" aria-label={title ?? body}>
        {title && <p className="exam-dialog__title">{title}</p>}
        <p className={title ? "exam-dialog__body" : "exam-dialog__title"}>{body}</p>
        <button className="btn btn--primary" onClick={onCancel}>
          {cancelLabel}
        </button>
        <button className="btn" onClick={onConfirm}>
          {confirmLabel}
        </button>
      </div>
    </div>
  );
}
