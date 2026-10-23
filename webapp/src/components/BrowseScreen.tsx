import { useCallback, useEffect, useState } from "react";
import { fetchBrowseQuestion, markQuestion, submitPracticeAnswer, unmarkQuestion } from "../api";
import { stringsFor } from "../i18n";
import type { BrowseResponse } from "../types";
import { OptionList } from "./OptionList";
import { ProgressCircles } from "./ProgressCircles";
import { QuestionCard } from "./QuestionCard";

type BrowseState =
  | { status: "loading" }
  | { status: "question"; data: BrowseResponse }
  | { status: "error" };

// Browse mode (issue #33): the market leader's primary study mode - page
// through the whole catalog in a stable order (backend.core.browse), one
// question per request via GET /api/questions/browse?index=N, with a
// `N von TOTAL` position indicator and prev/next only (no jump-to-question,
// no grid, no search - out of scope for v1). Answer state persists visually
// across navigation: the server's chosen_index/correct_index (from the
// user's last Attempt, or both null if untouched) drive the same red/green
// marker OptionList already renders for practice.
//
// Answering here reuses POST /api/practice/answer UNCHANGED (owner decision,
// issue #33 ticket) - there is no separate browse-answer endpoint, so both
// surfaces keep writing the one shared Attempt/SrsState rows.
export function BrowseScreen({
  initData,
  uiLang,
  initialIndex = 1,
}: {
  initData: string;
  uiLang: string | null;
  initialIndex?: number;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<BrowseState>({ status: "loading" });
  const [submitting, setSubmitting] = useState(false);

  const loadAt = useCallback(
    (index: number) => {
      setState({ status: "loading" });
      fetchBrowseQuestion(initData, index)
        .then((data) => setState({ status: "question", data }))
        .catch(() => setState({ status: "error" }));
    },
    [initData],
  );

  useEffect(() => {
    loadAt(initialIndex);
  }, [loadAt, initialIndex]);

  function handlePrev() {
    if (state.status !== "question" || state.data.index <= 1) return;
    loadAt(state.data.index - 1);
  }

  function handleNext() {
    if (state.status !== "question" || state.data.index >= state.data.total) return;
    loadAt(state.data.index + 1);
  }

  function handleSelect(chosenIndex: number) {
    if (state.status !== "question" || state.data.correct_index !== null) return;
    const { data } = state;
    setSubmitting(true);
    submitPracticeAnswer(initData, data.question_id, chosenIndex)
      .then((response) => {
        setState({
          status: "question",
          data: {
            ...data,
            chosen_index: chosenIndex,
            correct_index: response.correct_index,
            marked: response.marked,
            streak: response.streak,
            last_wrong: response.last_wrong,
          },
        });
      })
      .catch(() => setState({ status: "error" }))
      .finally(() => setSubmitting(false));
  }

  function handleToggleMark() {
    if (state.status !== "question") return;
    const { data } = state;
    const wasMarked = data.marked;
    const request = wasMarked
      ? unmarkQuestion(initData, data.question_id)
      : markQuestion(initData, data.question_id);
    request
      .then(() => setState({ status: "question", data: { ...data, marked: !wasMarked } }))
      .catch(() => {});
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

  const { data } = state;
  const reveal =
    data.correct_index !== null
      ? { correctIndex: data.correct_index, chosenIndex: data.chosen_index }
      : null;

  return (
    <div className="browse-screen">
      <div className="browse-screen__header">
        <ProgressCircles streak={data.streak} lastWrong={data.last_wrong} strings={strings} />
        <button
          className="btn btn--text"
          onClick={handleToggleMark}
          data-testid="mark-toggle"
        >
          {data.marked ? strings.unmarkButton : strings.markButton}
        </button>
      </div>
      <QuestionCard question={data} />
      <OptionList
        options={data.options}
        translations={data.translation?.options}
        disabled={submitting || data.correct_index !== null}
        onSelect={handleSelect}
        reveal={reveal}
      />
      <div className="browse-screen__nav">
        <button
          className="btn"
          onClick={handlePrev}
          disabled={submitting || data.index <= 1}
        >
          {strings.browsePrevButton}
        </button>
        <span className="browse-screen__position" data-testid="browse-position">
          {data.index} {strings.browsePositionLabel} {data.total}
        </span>
        <button
          className="btn"
          onClick={handleNext}
          disabled={submitting || data.index >= data.total}
        >
          {strings.browseNextButton}
        </button>
      </div>
    </div>
  );
}
