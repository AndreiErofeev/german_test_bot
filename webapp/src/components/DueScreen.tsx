import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { fetchDueQuestions } from "../api";
import { scopeLabel, stringsFor } from "../i18n";
import type { DueQuestion } from "../types";
import { BrowseScreen } from "./BrowseScreen";
import { QuestionRow } from "./QuestionRow";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; questions: DueQuestion[] }
  | { status: "error" };

// What the screen keeps while a question is open: the last list and its scroll.
export interface DueMemory {
  questions: DueQuestion[] | null;
  scrollTop: number;
}

export function newDueMemory(): DueMemory {
  return { questions: null, scrollTop: 0 };
}

// Reviews-due queue: the questions whose SRS review is due now, a button to
// practise only those, and an empty state that points at normal practice. A
// tap on a row opens the question in the browse detail (`detailIndex`, owned
// by the caller, who also handles Back); the list comes back with its scroll.
export function DueScreen({
  initData,
  uiLang,
  memory,
  detailIndex,
  onOpen,
  onReview,
  onPractice,
}: {
  initData: string;
  uiLang: string | null;
  memory: DueMemory;
  detailIndex: number | null;
  onOpen: (index: number) => void;
  onReview: () => void;
  onPractice: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<LoadState>(
    memory.questions ? { status: "ready", questions: memory.questions } : { status: "loading" },
  );
  const listRef = useRef<HTMLUListElement>(null);
  const requestSeq = useRef(0); // only the latest request may change the state

  // The remembered list stays on screen while a fresh one loads.
  const load = useCallback(() => {
    setState((prev) => (prev.status === "ready" ? prev : { status: "loading" }));
    const seq = ++requestSeq.current;
    fetchDueQuestions(initData)
      .then((data) => {
        if (seq !== requestSeq.current) return;
        memory.questions = data.questions;
        setState({ status: "ready", questions: data.questions });
      })
      .catch(() => {
        if (seq !== requestSeq.current) return;
        setState((prev) => (prev.status === "ready" ? prev : { status: "error" }));
      });
  }, [initData, memory]);

  useEffect(() => {
    if (detailIndex === null) load();
  }, [load, detailIndex]);

  const hasList = state.status === "ready" && detailIndex === null;
  useLayoutEffect(() => {
    if (hasList && listRef.current) listRef.current.scrollTop = memory.scrollTop;
  }, [hasList, memory]);

  const rows = useMemo(
    () =>
      state.status === "ready"
        ? state.questions.map((q) => (
            <QuestionRow
              key={q.question_id}
              index={q.index}
              label={`${scopeLabel(q.scope, strings)} #${q.catalog_number}`}
              note={q.capped_today ? strings.dueTomorrowLabel : undefined}
              preview={q.text_de}
              streak={q.streak}
              lastWrong={q.last_wrong}
              strings={strings}
              onOpen={onOpen}
            />
          ))
        : null,
    [state, strings, onOpen],
  );

  if (detailIndex !== null) {
    return <BrowseScreen initData={initData} uiLang={uiLang} initialIndex={detailIndex} />;
  }

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.dueErrorTitle}</p>
        <button className="btn btn--primary" onClick={load}>
          {strings.retryButton}
        </button>
      </div>
    );
  }

  const count = state.questions.length;
  if (count === 0) {
    return (
      <div className="due-screen due-screen--empty" data-testid="due-empty">
        <h1 className="due-screen__title">{strings.dueTitle}</h1>
        <div className="notice">
          <p className="notice__title">{strings.dueEmptyTitle}</p>
          <p className="notice__body">{strings.dueEmptyBody}</p>
        </div>
        <button className="btn btn--primary due-screen__action" onClick={onPractice}>
          {strings.practiceButton}
        </button>
      </div>
    );
  }

  // Questions capped today stay listed, but Review serves only the others.
  const reviewCount = state.questions.filter((q) => !q.capped_today).length;
  const subtitle =
    reviewCount === 0
      ? strings.dueSubtitleTomorrow
      : (reviewCount === 1 ? strings.dueSubtitleOne : strings.dueSubtitle).replace("{count}", String(reviewCount));
  return (
    <div className="due-screen" data-testid="due-screen">
      <header>
        <h1 className="due-screen__title">{strings.dueTitle}</h1>
        <p className="due-screen__subtitle">{subtitle}</p>
      </header>
      <ul
        className="due-screen__list"
        ref={listRef}
        onScroll={(event) => {
          memory.scrollTop = event.currentTarget.scrollTop;
        }}
      >
        {rows}
      </ul>
      <p className="due-screen__note">{strings.dueNote}</p>
      {reviewCount > 0 ? (
        <button className="btn btn--primary due-screen__action" onClick={onReview}>
          {strings.dueReviewButton.replace("{count}", String(reviewCount))}
        </button>
      ) : (
        <button className="btn btn--primary due-screen__action" onClick={onPractice}>
          {strings.practiceButton}
        </button>
      )}
    </div>
  );
}
