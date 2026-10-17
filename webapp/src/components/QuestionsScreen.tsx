import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { fetchQuestionList } from "../api";
import { scopeLabel, stringsFor } from "../i18n";
import type { QuestionFilter, QuestionListResponse, QuestionStatus } from "../types";
import { useBackButton } from "../useBackButton";
import { BrowseScreen } from "./BrowseScreen";
import { QuestionRow } from "./QuestionRow";

const SEARCH_DELAY_MS = 250;
const FILTERS: QuestionFilter[] = ["all", "unseen", "seen"];

// What the tab remembers while it is closed or a question is open: the
// search, the filter, the scroll position and the last list.
export interface QuestionsMemory {
  filter: QuestionFilter;
  query: string;
  scrollTop: number;
  data: QuestionListResponse | null;
}

export function newQuestionsMemory(): QuestionsMemory {
  return { filter: "all", query: "", scrollTop: 0, data: null };
}

const LEGEND: { status: QuestionStatus; key: "statusLearned" | "statusInProgress" | "statusNotSeen" }[] = [
  { status: "learned", key: "statusLearned" },
  { status: "in_progress", key: "statusInProgress" },
  { status: "not_seen", key: "statusNotSeen" },
];

// Questions tab: every question of the user's pool with a status dot, a
// search (catalog number or German text) and an all/unseen/seen filter. A tap
// opens the question in the browse detail; Back returns to the same view.
export function QuestionsScreen({
  initData,
  uiLang,
  memory,
}: {
  initData: string;
  uiLang: string | null;
  memory: QuestionsMemory;
}) {
  const strings = stringsFor(uiLang);
  const [filter, setFilter] = useState(memory.filter);
  const [input, setInput] = useState(memory.query);
  const [query, setQuery] = useState(memory.query);
  const [data, setData] = useState(memory.data);
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState(false); // after Retry, until the answer
  const [attempt, setAttempt] = useState(0); // Retry bumps it to fetch again
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const requestSeq = useRef(0);

  memory.filter = filter;
  memory.query = input;
  memory.data = data;

  // A new filter or search shows a new list: back to the top.
  const scrollToTop = useCallback(() => {
    memory.scrollTop = 0;
    if (listRef.current) listRef.current.scrollTop = 0;
  }, [memory]);

  // Debounce: the list is searched after a pause in typing.
  useEffect(() => {
    if (input.trim() === query) return;
    const timer = setTimeout(() => {
      if (input.trim() !== query) scrollToTop();
      setQuery(input.trim());
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [input, query, scrollToTop]);

  useEffect(() => {
    if (openIndex !== null) {
      requestSeq.current += 1; // a response still in flight is dropped
      return;
    }
    const seq = ++requestSeq.current;
    fetchQuestionList(initData, filter, query)
      .then((response) => {
        if (seq !== requestSeq.current) return;
        setData(response);
        setFailed(false);
        setPending(false);
      })
      .catch(() => {
        if (seq !== requestSeq.current) return;
        setFailed(true);
        setPending(false);
      });
  }, [initData, filter, query, openIndex, attempt]);

  // Back to the list: the saved scroll position comes back once the rows exist.
  const hasRows = data !== null && openIndex === null && !failed && !pending;
  useLayoutEffect(() => {
    if (hasRows && listRef.current) listRef.current.scrollTop = memory.scrollTop;
  }, [hasRows, memory]);

  const open = useCallback((index: number) => setOpenIndex(index), []);
  const close = useCallback(() => setOpenIndex(null), []);
  const hasNativeBack = useBackButton(openIndex !== null ? close : null);

  const rows = useMemo(
    () =>
      data?.rows.map((row) => (
        <QuestionRow
          key={row.question_id}
          index={row.index}
          label={`${scopeLabel(row.scope, strings)} #${row.catalog_number}`}
          preview={row.text_de}
          status={row.status}
          statusLabel={
            strings[LEGEND.find((item) => item.status === row.status)!.key]
          }
          onOpen={open}
        />
      )),
    [data, strings, open],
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

  const counts = data?.counts;
  const pillLabels: Record<QuestionFilter, string> = {
    all: strings.filterAll,
    unseen: strings.filterUnseen,
    seen: strings.filterSeen,
  };

  return (
    <div className="questions" data-testid="questions">
      <header>
        <h1 className="questions__title">{strings.tabQuestions}</h1>
        {counts && (
          <p className="questions__subtitle">
            {strings.questionsSubtitle
              .replace("{total}", String(counts.all))
              .replace("{explored}", String(counts.seen))}
          </p>
        )}
      </header>

      <label className="questions__search">
        <svg viewBox="0 0 18 18" aria-hidden="true">
          <circle cx="8" cy="8" r="5.5" />
          <path d="m12.5 12.5 4 4" />
        </svg>
        <input
          type="search"
          maxLength={100}
          value={input}
          placeholder={strings.questionsSearchPlaceholder}
          aria-label={strings.questionsSearchPlaceholder}
          onChange={(event) => setInput(event.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
      </label>

      <div className="questions__pills" role="group" aria-label={strings.questionsFiltersLabel}>
        {FILTERS.map((value) => (
          <button
            key={value}
            className={`questions__pill${value === filter ? " questions__pill--active" : ""}`}
            aria-pressed={value === filter}
            onClick={() => {
              if (value === filter) return;
              scrollToTop();
              setFilter(value);
            }}
          >
            {counts ? `${pillLabels[value]} · ${counts[value]}` : pillLabels[value]}
          </button>
        ))}
      </div>

      <ul className="questions__legend" aria-label={strings.questionsLegendLabel}>
        {LEGEND.map(({ status, key }) => (
          <li key={status}>
            <span className={`status-dot status-dot--${status}`} aria-hidden="true" />
            {strings[key]}
          </li>
        ))}
      </ul>

      {failed ? (
        <div className="notice questions__error" role="alert">
          <p className="notice__title">{strings.questionsLoadError}</p>
          <button
            className="btn btn--primary"
            onClick={() => {
              setFailed(false);
              setPending(true);
              setAttempt((n) => n + 1);
            }}
          >
            {strings.retryButton}
          </button>
        </div>
      ) : pending ? (
        <p className="notice__body">{strings.loading}</p>
      ) : data && data.rows.length === 0 ? (
        <p className="notice__body">{strings.questionsEmpty}</p>
      ) : (
        <ul
          className="questions__list"
          ref={listRef}
          onScroll={(event) => {
            memory.scrollTop = event.currentTarget.scrollTop;
          }}
        >
          {rows}
        </ul>
      )}
    </div>
  );
}
