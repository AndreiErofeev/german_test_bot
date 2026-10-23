// Mirrors the JSON contract documented in
// backend/api/routes/dashboard.py (GET /api/me/dashboard).

export interface MasteryEntry {
  topic: string | null;
  mastery: number;
  attempted: number;
  total: number;
}

export interface WeakQuestion {
  catalog_number: number;
  scope: string;
  text_de: string;
}

export type AdSlot = "home_banner" | "practice_banner";

export interface Ad {
  text: string | null;
  link_url: string | null;
  image_url: string | null; // relative same-origin path
}

export interface DashboardResponse {
  ui_lang: string | null;
  readiness: number;
  streak_days: number;
  due_count: number;
  pool_size: number;
  mastery: MasteryEntry[];
  weakest_questions: WeakQuestion[];
  ads?: Partial<Record<AdSlot, Ad>>; // only enabled Mini App slots; absent when none is on
  has_attempts: boolean; // cold-start signal (issue #20): false -> empty state instead of the readiness hero
  explored_count: number; // pool questions with at least one attempt (Home progress bar)
  bundesland: string | null; // null -> settings nudge (issue #20)
  marked_count: number; // issue #32: size of the user's manual mark set
  bg_color: string | null; // background colour key (see SettingsResponse); null = Telegram theme
}

// Mirrors the JSON contract documented in backend/api/routes/practice.py /
// backend/api/routes/exam.py (issue #11).

export interface QuestionOption {
  index: number; // catalog index - submit this back, not the array position
  text: string;
}

export interface QuestionTranslationPayload {
  text: string;
  options: QuestionOption[]; // same display order/permutation as `options`
}

export interface QuestionPayload {
  question_id: number;
  catalog_number: number;
  scope: string;
  text_de: string;
  options: QuestionOption[]; // already in server-shuffled display order
  translation: QuestionTranslationPayload | null;
  image_url: string | null;
}

// A question's progress circles: `streak` 0-3 greens, `last_wrong` = one red.
export interface QuestionProgress {
  streak: number;
  last_wrong: boolean;
}

// `marked` (issue #32) and the progress ride alongside QuestionPayload rather
// than on it - QuestionPayload is also used by the exam routes, which never
// mark and show no progress.
export type PracticeNextResponse =
  | { no_more: true; capped_today?: boolean } // capped_today: due practice, the rest is capped for today
  | ({
      no_more: false;
      marked: boolean;
      show_translations: boolean; // the user's flag; the translation in the payload is shown only when true
      translation_lang: string | null;
    } & QuestionPayload &
      QuestionProgress);

// GET /api/practice/due (backend/api/routes/practice.py).
export interface DueQuestion extends QuestionProgress {
  question_id: number;
  index: number; // browse position, for fetchBrowseQuestion
  scope: string;
  catalog_number: number;
  text_de: string;
  marked: boolean;
  capped_today: boolean; // 3 practice answers today: due practice serves it again tomorrow
}

export interface DueQuestionsResponse {
  questions: DueQuestion[];
}

// Which questions GET /api/practice/next serves; "due" = only due reviews, "saved" = today's saved round.
export type PracticeSource = "mixed" | "due" | "saved";

// Mirrors the JSON contract documented in backend/api/routes/settings.py
// (issue #16).
export interface SettingsResponse {
  ui_lang: string | null;
  translation_lang: string | null;
  show_translations: boolean;
  bundesland: string | null;
  reminder_time: string | null; // "HH:MM" or null (opted out)
  reminder_hour_choices: number[];
  auto_mark_wrong: boolean; // issue #32, default true
  auto_unmark_learned: boolean; // default true: unsave a question once it is Learned
  bg_color: string | null; // "cream" | "mint" | "sky" | "lavender" | "rose"; null = Telegram theme background
}

export type SettingsPatch = Partial<{
  ui_lang: string;
  translation_lang: string;
  show_translations: boolean;
  bundesland: string;
  reminder_time: string | null;
  auto_mark_wrong: boolean;
  auto_unmark_learned: boolean;
  bg_color: string | null;
}>;

// Mirrors the JSON contract documented in backend/api/routes/browse.py
// (issue #33). `chosen_index`/`correct_index` are both null for a question
// the user has never answered - the client renders no marker (grey) in that
// case rather than leaking the correct option early.
export interface BrowseResponse extends QuestionPayload, QuestionProgress {
  marked: boolean;
  index: number;
  total: number;
  chosen_index: number | null;
  correct_index: number | null;
}

// Mirrors GET /api/questions/list (backend/api/routes/browse.py). `index` is
// the row's browse position, for fetchBrowseQuestion.
export type QuestionFilter = "all" | "unseen" | "seen";

export interface QuestionRowData extends QuestionProgress {
  question_id: number;
  index: number;
  scope: string;
  catalog_number: number;
  text_de: string;
  marked: boolean;
}

export interface QuestionListResponse {
  rows: QuestionRowData[];
  counts: Record<QuestionFilter, number>;
}

// Mirrors the JSON contract documented in backend/api/routes/marks.py
// (issue #32).
export interface MarkedQuestion {
  question_id: number;
  catalog_number: number;
  scope: string;
  text_de: string;
}

export interface MarksResponse {
  marks: MarkedQuestion[];
}

export interface ExplanationPayload {
  why: string;
  hint: string;
}

export interface PracticeAnswerResponse extends QuestionProgress {
  is_correct: boolean;
  correct_index: number;
  explanation: ExplanationPayload | null;
  marked: boolean; // issue #32 review fix: post-auto-mark state, single source of truth for the mark toggle
}

export interface ExamActiveState {
  active: true;
  session_id: number;
  question_count: number;
  expires_at: string;
  current_index: number; // first unanswered question (the last one when all are answered)
  answers: Record<string, number>; // exam index -> chosen catalog option
  questions: QuestionPayload[]; // all of them, in exam order; option order stable per question
}

export interface ExamMissedQuestion {
  scope: string;
  catalog_number: number;
  topic: string | null;
}

export interface ExamResultPayload {
  finished: true;
  score: number;
  passed: boolean;
  pass_mark: number;
  question_count: number; // issue #26: lets a reopened result show "score/total"
  weakest: ExamMissedQuestion[];
}

export interface ExamInactiveState {
  active: false;
  last_result: ExamResultPayload | null;
}

export type ExamStateResponse = ExamActiveState | ExamInactiveState;
export interface ExamAnswerResponse {
  session_id: number;
  answers: Record<string, number>;
}

// Mirrors the JSON contract documented in backend/api/routes/exam.py's
// GET /review (issue #22).
export interface ExamReviewItem {
  question: QuestionPayload;
  chosen_index: number | null; // null when the question timed out unanswered
  correct_index: number;
  explanation: ExplanationPayload | null;
}

export interface ExamReviewResponse {
  items: ExamReviewItem[];
}
