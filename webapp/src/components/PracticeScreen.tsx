import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchPracticeNext,
  markQuestion,
  patchSettings,
  submitPracticeAnswer,
  unmarkQuestion,
} from "../api";
import { TRANSLATION_LANG_CODES, stringsFor } from "../i18n";
import type { Ad, ExplanationPayload, PracticeSource, QuestionPayload, QuestionProgress } from "../types";
import { AdBanner } from "./AdBanner";
import { OptionList } from "./OptionList";
import { ProgressCircles } from "./ProgressCircles";
import { QuestionCard } from "./QuestionCard";

type PracticeState =
  | { status: "loading" }
  | { status: "question"; question: QuestionPayload }
  | {
      status: "revealed";
      question: QuestionPayload;
      chosenIndex: number;
      correctIndex: number;
      explanation: ExplanationPayload | null;
      showExplanation: boolean;
    }
  | { status: "done"; cappedToday: boolean }
  | { status: "error" };

// Practice loop (issue #11): GET next -> render -> POST answer -> reveal
// (+ optional Why?) -> Next fetches the next question. `no_more` renders a
// friendly done-state with the between-sessions ad placeholder (design §6).
// Telegram's Back button leaves the flow.
export function PracticeScreen({
  initData,
  uiLang,
  ad,
  source = "mixed",
}: {
  initData: string;
  uiLang: string | null;
  ad?: Ad;
  source?: PracticeSource;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<PracticeState>({ status: "loading" });
  const [submitting, setSubmitting] = useState(false);
  // Mark state (issue #32) travels alongside `state` rather than inside it -
  // it's a property of the currently-shown question, not of the
  // loading/question/revealed/done/error phase.
  const [marked, setMarked] = useState(false);
  // Circles of the shown question: from /next, then from the answer response.
  const [progress, setProgress] = useState<QuestionProgress | null>(null);
  // The user's translation settings ride along each question payload. The
  // Translate toggle writes the same `show_translations` flag as Settings.
  const [showTranslations, setShowTranslations] = useState(true);
  const [translationLang, setTranslationLang] = useState<string | null>(null);
  const [togglingTranslate, setTogglingTranslate] = useState(false);
  // A /next response may carry a show_translations read before a toggle PATCH
  // landed; it must not overwrite the toggle. `toggleEpoch` counts toggles,
  // `translatePending` is true while one PATCH is in flight.
  const toggleEpoch = useRef(0);
  const translatePending = useRef(false);

  const loadNext = useCallback(() => {
    setState({ status: "loading" });
    const epochAtStart = toggleEpoch.current;
    const pendingAtStart = translatePending.current;
    fetchPracticeNext(initData, source)
      .then((response) => {
        if (response.no_more) {
          setState({ status: "done", cappedToday: response.capped_today === true });
          return;
        }
        setState({ status: "question", question: response });
        setMarked(response.marked);
        setProgress(response);
        if (!pendingAtStart && !translatePending.current && toggleEpoch.current === epochAtStart) {
          setShowTranslations(response.show_translations);
        }
        setTranslationLang(response.translation_lang);
      })
      .catch(() => setState({ status: "error" }));
  }, [initData, source]);

  useEffect(() => {
    loadNext();
  }, [loadNext]);

  // Optimistic-free, same as SettingsScreen: `marked` only flips once the
  // server confirms the write, and stays as-is on failure.
  function handleToggleMark(questionId: number) {
    const wasMarked = marked;
    const request = wasMarked ? unmarkQuestion(initData, questionId) : markQuestion(initData, questionId);
    request.then(() => setMarked(!wasMarked)).catch(() => {});
  }

  // Optimistic: flips at once, goes back to the previous value if the PATCH fails.
  function handleToggleTranslate() {
    const previous = showTranslations;
    toggleEpoch.current += 1;
    translatePending.current = true;
    setShowTranslations(!previous);
    setTogglingTranslate(true);
    patchSettings(initData, { show_translations: !previous })
      .then((data) => setShowTranslations(data.show_translations))
      .catch(() => setShowTranslations(previous))
      .finally(() => {
        translatePending.current = false;
        setTogglingTranslate(false);
      });
  }

  function handleSelect(question: QuestionPayload, chosenIndex: number) {
    setSubmitting(true);
    submitPracticeAnswer(initData, question.question_id, chosenIndex)
      .then((response) => {
        setState({
          status: "revealed",
          question,
          chosenIndex,
          correctIndex: response.correct_index,
          explanation: response.explanation,
          showExplanation: false,
        });
        // Server-authoritative: apply_auto_mark may have just changed the
        // mark state (issue #32 review fix) - reflect that here instead of
        // leaving `marked` stale until the next GET /practice/next.
        setMarked(response.marked);
        setProgress(response);
      })
      .catch(() => setState({ status: "error" }))
      .finally(() => setSubmitting(false));
  }

  function handleShowExplanation() {
    setState((prev) => (prev.status === "revealed" ? { ...prev, showExplanation: true } : prev));
  }

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.genericErrorTitle}</p>
        <p className="notice__body">{strings.genericErrorBody}</p>
      </div>
    );
  }

  if (state.status === "done") {
    const [title, body] =
      source === "saved"
        ? [strings.savedDoneTitle, strings.savedDoneBody]
        : source !== "due"
          ? [strings.practiceDoneTitle, strings.practiceDoneBody]
          : state.cappedToday
            ? [strings.dueDoneTodayTitle, strings.dueDoneTodayBody]
            : [strings.dueDoneTitle, strings.dueDoneBody];
    return (
      <div className="practice-screen practice-screen--done" data-testid="practice-done">
        <p className="notice__title">{title}</p>
        <p className="notice__body">{body}</p>
        <AdBanner ad={ad} uiLang={uiLang} />
      </div>
    );
  }

  const { question } = state;
  const hasTranslationLang = (TRANSLATION_LANG_CODES as readonly string[]).includes(translationLang ?? "");
  const shownTranslation = hasTranslationLang && showTranslations;
  const reveal =
    state.status === "revealed"
      ? { correctIndex: state.correctIndex, chosenIndex: state.chosenIndex }
      : null;

  return (
    <div className="practice-screen">
      <div className="practice-screen__header">
        {progress && (
          <ProgressCircles streak={progress.streak} lastWrong={progress.last_wrong} strings={strings} />
        )}
        <div className="practice-screen__header-end">
          {hasTranslationLang && (
            <button
              type="button"
              role="switch"
              aria-checked={showTranslations}
              className={`translate-toggle${showTranslations ? " translate-toggle--on" : ""}`}
              disabled={togglingTranslate}
              onClick={handleToggleTranslate}
            >
              {strings.translateToggleLabel}
            </button>
          )}
          <button
            className="btn btn--text"
            onClick={() => handleToggleMark(question.question_id)}
            data-testid="mark-toggle"
          >
            {marked ? strings.unmarkButton : strings.markButton}
          </button>
        </div>
      </div>
      <QuestionCard question={shownTranslation ? question : { ...question, translation: null }} />
      <OptionList
        options={question.options}
        translations={shownTranslation ? question.translation?.options : null}
        disabled={submitting || state.status === "revealed"}
        onSelect={(index) => handleSelect(question, index)}
        reveal={reveal}
      />
      {state.status === "revealed" && (
        <div className="practice-screen__actions">
          {state.explanation && !state.showExplanation && (
            <button className="btn" onClick={handleShowExplanation}>
              {strings.whyButton}
            </button>
          )}
          {state.showExplanation && state.explanation && (
            <div className="explanation" data-testid="explanation">
              <p>💡 {state.explanation.why}</p>
              <p>🧠 {state.explanation.hint}</p>
            </div>
          )}
          <button className="btn btn--primary" onClick={loadNext}>
            {strings.nextButton}
          </button>
        </div>
      )}
    </div>
  );
}
