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

export interface DashboardResponse {
  ui_lang: string | null;
  readiness: number;
  streak_days: number;
  due_count: number;
  pool_size: number;
  mastery: MasteryEntry[];
  weakest_questions: WeakQuestion[];
  ads_enabled: boolean;
  has_attempts: boolean; // cold-start signal (issue #20): false -> empty state instead of the readiness hero
  bundesland: string | null; // null -> settings nudge (issue #20)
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

export type PracticeNextResponse = { no_more: true } | ({ no_more: false } & QuestionPayload);

// Mirrors the JSON contract documented in backend/api/routes/settings.py
// (issue #16).
export interface SettingsResponse {
  ui_lang: string | null;
  translation_lang: string | null;
  show_translations: boolean;
  bundesland: string | null;
  reminder_time: string | null; // "HH:MM" or null (opted out)
  reminder_hour_choices: number[];
}

export type SettingsPatch = Partial<{
  ui_lang: string;
  translation_lang: string;
  show_translations: boolean;
  bundesland: string;
  reminder_time: string | null;
}>;

export interface ExplanationPayload {
  why: string;
  hint: string;
}

export interface PracticeAnswerResponse {
  is_correct: boolean;
  correct_index: number;
  explanation: ExplanationPayload | null;
}

export interface ExamActiveState {
  active: true;
  session_id: number;
  question_count: number;
  expires_at: string;
  current_index: number;
  question: QuestionPayload;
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
  weakest: ExamMissedQuestion[];
}

export interface ExamInactiveState {
  active: false;
  last_result: ExamResultPayload | null;
}

export type ExamStateResponse = ExamActiveState | ExamInactiveState;
export type ExamAnswerResponse = ExamActiveState | ExamResultPayload;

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
