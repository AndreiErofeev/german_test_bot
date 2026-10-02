import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, fetchExamState, startExam, submitExamAnswer } from "../api";
import { formatCountdown, msUntil } from "../countdown";
import { scopeLabel, stringsFor } from "../i18n";
import type { ExamActiveState, ExamResultPayload } from "../types";
import { ExamProgress } from "./ExamProgress";
import { ExamReview } from "./ExamReview";
import { OptionList } from "./OptionList";
import { QuestionCard } from "./QuestionCard";

type ExamScreenState =
  | { status: "loading" }
  | { status: "framing"; lastResult: ExamResultPayload | null }
  | { status: "active"; data: ExamActiveState }
  | { status: "result"; result: ExamResultPayload }
  | { status: "onboarding_required" }
  | { status: "error" };

// Exam lifecycle (issue #11, framing added in #18): on mount, GET /state
// decides where to land - an in-progress session resumes straight in,
// otherwise the pre-exam framing renders and POST /start only fires on the
// user's Start tap (never automatically). From there, option taps POST
// /answer with NO reveal - the next question (or the finished result)
// renders immediately. The countdown to `expires_at` is display only; the
// server's `is_expired` is authoritative. A 409 (index-mismatch) or 410
// (finished/expired) from /answer, or the local countdown hitting zero, all
// resync via GET /state. The framing keeps GET /state's `last_result`
// (issue #26) so a user who left the result screen can reopen it - and its
// review - without starting a new exam.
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
  const [timeLeftMs, setTimeLeftMs] = useState(0);
  // The review flow (issue #22) renders on top of the result screen; exiting
  // it always goes straight to the dashboard (onExit), not back to the
  // result screen.
  const [reviewing, setReviewing] = useState(false);
  // GET /state at mount is safe to run twice, but the guard is kept anyway
  // (issue #18) to avoid a redundant duplicate fetch under React StrictMode's
  // dev-mode double effect invocation.
  const startedRef = useRef(false);
  // Countdown-zero resync (issue: reshuffle-under-finger fix) fires once per
  // expires_at, not once per tick - a client clock ahead of the server's
  // would otherwise resync at 1 Hz for the whole skew window.
  const zeroSyncRef = useRef<string | null>(null);

  const syncFromServer = useCallback(() => {
    fetchExamState(initData)
      .then((response) => {
        if (response.active) {
          setState({ status: "active", data: response });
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
          setState({ status: "active", data: response });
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
        setState({ status: "active", data });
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
    // response - GET /state reshuffles option order on every call, which
    // would swap the options out from under the user's finger. Just check
    // back again in a few seconds instead of resyncing every tick.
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

  function handleSelect(chosenIndex: number) {
    if (state.status !== "active") return;
    const { session_id, current_index } = state.data;
    setSubmitting(true);
    submitExamAnswer(initData, session_id, current_index, chosenIndex)
      .then((response) => {
        if ("finished" in response) {
          setState({ status: "result", result: response });
        } else {
          setState({ status: "active", data: response });
        }
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && (error.status === 409 || error.status === 410)) {
          syncFromServer();
        } else {
          setState({ status: "error" });
        }
      })
      .finally(() => setSubmitting(false));
  }

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "framing") {
    const { lastResult } = state;
    return (
      <div className="notice" data-testid="exam-framing">
        <p className="notice__title">{strings.examFramingTitle}</p>
        <p className="notice__body exam-framing__rules">{strings.examFramingRules}</p>
        <button className="btn btn--primary" onClick={handleStart} disabled={starting}>
          {strings.examStartButton}
        </button>
        {/* Disabled while Start is in flight: its resolve would otherwise
            pull the user out of the reopened result (or its review). */}
        {lastResult && (
          <button
            className="btn exam-framing__last-result"
            onClick={() => setState({ status: "result", result: lastResult })}
            disabled={starting}
          >
            {strings.examLastResultButton}
          </button>
        )}
      </div>
    );
  }

  if (state.status === "onboarding_required") {
    return (
      <div className="notice" data-testid="exam-onboarding-required">
        <p className="notice__title">{strings.examOnboardingTitle}</p>
        <p className="notice__body">{strings.examOnboardingBody}</p>
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.errorTitle}</p>
        <p className="notice__body">{strings.errorBody}</p>
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
      </div>
    );
  }

  if (state.status === "result") {
    const { result } = state;

    if (reviewing) {
      return <ExamReview initData={initData} uiLang={uiLang} onExit={onExit} />;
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
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
      </div>
    );
  }

  const { data } = state;
  return (
    <div className="exam-screen">
      <button className="btn btn--text" onClick={onExit}>
        {strings.examExitButton}
      </button>
      <ExamProgress
        current={data.current_index}
        total={data.question_count}
        timeLeft={formatCountdown(timeLeftMs)}
        strings={strings}
      />
      <QuestionCard question={data.question} />
      <OptionList options={data.question.options} disabled={submitting} onSelect={handleSelect} />
    </div>
  );
}
