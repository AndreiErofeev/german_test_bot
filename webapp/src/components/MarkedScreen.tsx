import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchQuestionList, unmarkQuestion } from "../api";
import { scopeLabel, stringsFor } from "../i18n";
import type { QuestionRowData } from "../types";
import { useBackButton } from "../useBackButton";
import { BrowseScreen } from "./BrowseScreen";
import { QuestionRow } from "./QuestionRow";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; rows: QuestionRowData[] }
  | { status: "error" };

// Saved tab: the saved questions of the user's pool as Questions-tab rows.
// A tap opens the question; the bookmark unsaves it at once and rolls back,
// with an error, when the server refuses. "Practise all N" starts the saved
// round, so N is exactly the set that round draws from.
export function MarkedScreen({
  initData,
  uiLang,
  onPractice,
  dashboardCount,
  onCountChange,
}: {
  initData: string;
  uiLang: string | null;
  onPractice: () => void;
  dashboardCount: number;
  onCountChange: (count: number) => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [unsaveFailed, setUnsaveFailed] = useState(false);
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  // The latest list request wins. A response that started before an unsave is
  // stale too: it may still show the unsaved row. It is made up for by one
  // more load once no unsave is open.
  const listSeq = useRef(0);
  const unsaveEpoch = useRef(0);
  const unsavesOpen = useRef(0);
  const reloadWanted = useRef(false);
  const detailOpen = useRef(false);
  detailOpen.current = openIndex !== null;

  // `userCaused`: the load answers a user action; a make-up load must not clear the unsave error.
  const loadList = useCallback((userCaused: boolean) => {
    const seq = ++listSeq.current;
    const epochAtStart = unsaveEpoch.current;
    const unsaveOpenAtStart = unsavesOpen.current > 0;
    fetchQuestionList(initData, "all", "")
      .then((data) => {
        if (seq !== listSeq.current) return;
        if (epochAtStart !== unsaveEpoch.current || unsaveOpenAtStart) {
          if (unsavesOpen.current > 0) reloadWanted.current = true;
          else if (!detailOpen.current) loadList(false);
          return;
        }
        if (userCaused) setUnsaveFailed(false);
        setState({ status: "ready", rows: data.rows.filter((r) => r.marked) });
      })
      .catch(() => setState((prev) => (prev.status === "ready" ? prev : { status: "error" })));
  }, [initData]);

  useEffect(() => {
    if (openIndex === null) loadList(true);
  }, [loadList, openIndex]);

  // The dashboard count may come from before an unsave: the list count wins.
  const count = state.status === "ready" ? state.rows.length : null;
  useEffect(() => {
    if (count !== null) onCountChange(count);
  }, [count, dashboardCount, onCountChange]);

  const open = useCallback((index: number) => setOpenIndex(index), []);
  const close = useCallback(() => setOpenIndex(null), []);
  const hasNativeBack = useBackButton(openIndex !== null ? close : null);

  const shownRows = useRef<QuestionRowData[]>([]);
  shownRows.current = state.status === "ready" ? state.rows : [];

  const unsave = useCallback(
    (questionId: number) => {
      const removed = shownRows.current.find((r) => r.question_id === questionId);
      unsaveEpoch.current += 1;
      setUnsaveFailed(false);
      setState((prev) =>
        prev.status === "ready"
          ? { status: "ready", rows: prev.rows.filter((r) => r.question_id !== questionId) }
          : prev,
      );
      unsavesOpen.current += 1;
      const settle = () => {
        unsavesOpen.current -= 1;
        if (unsavesOpen.current === 0 && reloadWanted.current) {
          reloadWanted.current = false;
          if (!detailOpen.current) loadList(false);
        }
      };
      unmarkQuestion(initData, questionId).then(settle, () => {
        settle();
        setUnsaveFailed(true);
        setState((prev) => {
          if (prev.status !== "ready" || !removed) return prev;
          if (prev.rows.some((r) => r.question_id === questionId)) return prev;
          return { status: "ready", rows: [...prev.rows, removed].sort((a, b) => a.index - b.index) };
        });
      });
    },
    [initData, loadList],
  );

  const rows = useMemo(
    () =>
      state.status === "ready"
        ? state.rows.map((row) => (
            <QuestionRow
              key={row.question_id}
              index={row.index}
              label={`${scopeLabel(row.scope, strings)} #${row.catalog_number}`}
              preview={row.text_de}
              streak={row.streak}
              lastWrong={row.last_wrong}
              strings={strings}
              onOpen={open}
              questionId={row.question_id}
              unsaveLabel={strings.savedUnsaveLabel}
              onUnsave={unsave}
            />
          ))
        : null,
    [state, strings, open, unsave],
  );

  if (openIndex !== null) {
    return (
      <>
        {!hasNativeBack && (
          <button className="btn btn--text flow-back" onClick={close}>
            {strings.backButton}
          </button>
        )}
        <BrowseScreen initData={initData} uiLang={uiLang} initialIndex={openIndex} />
      </>
    );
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

  const total = state.rows.length;
  return (
    <div className="saved-screen" data-testid="saved">
      <header>
        <h1 className="saved-screen__title">{strings.savedTitle}</h1>
        <p className="saved-screen__subtitle">{strings.savedSubtitle.replace("{count}", String(total))}</p>
      </header>

      {unsaveFailed && (
        <p className="saved-screen__error" role="alert">
          {strings.savedUnsaveError}
        </p>
      )}

      {total === 0 ? (
        <p className="notice__body" data-testid="saved-empty">
          {strings.savedEmpty}
        </p>
      ) : (
        <>
          <ul className="saved-screen__list">{rows}</ul>
          <p className="saved-screen__note">{strings.savedHint}</p>
          <button className="btn btn--primary saved-screen__action" onClick={onPractice}>
            {strings.savedPractiseButton.replace("{count}", String(total))}
          </button>
        </>
      )}
    </div>
  );
}
