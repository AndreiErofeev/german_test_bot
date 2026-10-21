import type {
  BrowseResponse,
  DashboardResponse,
  DueQuestionsResponse,
  ExamActiveState,
  ExamAnswerResponse,
  ExamResultPayload,
  ExamReviewResponse,
  ExamStateResponse,
  MarksResponse,
  PracticeAnswerResponse,
  PracticeNextResponse,
  PracticeSource,
  QuestionFilter,
  QuestionListResponse,
  SettingsPatch,
  SettingsResponse,
} from "./types";

// Thrown by authedJson on a non-2xx response; `status` lets callers branch
// on specific codes (e.g. exam's 409 index-mismatch resync, 410 expired/
// finished, start's 409 "no bundesland").
export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(`API request failed: ${status}`);
    this.status = status;
    this.body = body;
  }
}

async function authedJson<T>(path: string, initData: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { ...init.headers, Authorization: `tma ${initData}` },
  });
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // no/invalid JSON body - leave body null
    }
    throw new ApiError(response.status, body);
  }
  return (await response.json()) as T;
}

// GET /api/me/dashboard, authed via Telegram initData (backend/api/auth.py).
export async function fetchDashboard(initData: string): Promise<DashboardResponse> {
  return authedJson<DashboardResponse>("/api/me/dashboard", initData);
}

// GET /api/practice/next (backend/api/routes/practice.py). `source` "due"
// serves only due questions; omitted = the default mix.
export function fetchPracticeNext(
  initData: string,
  source: PracticeSource = "mixed",
): Promise<PracticeNextResponse> {
  const query = source === "mixed" ? "" : `?source=${source}`;
  return authedJson<PracticeNextResponse>(`/api/practice/next${query}`, initData);
}

// GET /api/practice/due (backend/api/routes/practice.py).
export function fetchDueQuestions(initData: string): Promise<DueQuestionsResponse> {
  return authedJson<DueQuestionsResponse>("/api/practice/due", initData);
}

// POST /api/practice/answer (backend/api/routes/practice.py).
export function submitPracticeAnswer(
  initData: string,
  questionId: number,
  chosenIndex: number,
): Promise<PracticeAnswerResponse> {
  return authedJson<PracticeAnswerResponse>("/api/practice/answer", initData, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question_id: questionId, chosen_index: chosenIndex }),
  });
}

// GET /api/questions/browse?index=N (backend/api/routes/browse.py, issue #33).
export function fetchBrowseQuestion(initData: string, index: number): Promise<BrowseResponse> {
  return authedJson<BrowseResponse>(`/api/questions/browse?index=${index}`, initData);
}

// GET /api/questions/list (backend/api/routes/browse.py): the Questions tab.
export function fetchQuestionList(
  initData: string,
  filter: QuestionFilter,
  query: string,
): Promise<QuestionListResponse> {
  const params = new URLSearchParams({ filter, q: query });
  return authedJson<QuestionListResponse>(`/api/questions/list?${params}`, initData);
}

// POST /api/exam/start (backend/api/routes/exam.py). Resumes an in-progress
// exam automatically server-side; 409 (no bundesland yet) surfaces as an
// ApiError for the caller to turn into the onboarding-required screen.
export function startExam(initData: string): Promise<ExamActiveState> {
  return authedJson<ExamActiveState>("/api/exam/start", initData, { method: "POST" });
}

// GET /api/exam/state (backend/api/routes/exam.py).
export function fetchExamState(initData: string): Promise<ExamStateResponse> {
  return authedJson<ExamStateResponse>("/api/exam/state", initData);
}

// POST /api/exam/answer (backend/api/routes/exam.py): saves or replaces the
// answer to any question. A 410 (finished/expired) surfaces as an ApiError -
// the caller resyncs via fetchExamState.
export function submitExamAnswer(
  initData: string,
  sessionId: number,
  index: number,
  chosenIndex: number,
): Promise<ExamAnswerResponse> {
  return authedJson<ExamAnswerResponse>("/api/exam/answer", initData, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, index, chosen_index: chosenIndex }),
  });
}

// POST /api/exam/finish (backend/api/routes/exam.py): scores the saved
// answers (unanswered = wrong). A 410 (already finished) surfaces as an
// ApiError - the caller resyncs via fetchExamState.
export function finishExam(initData: string, sessionId: number): Promise<ExamResultPayload> {
  return authedJson<ExamResultPayload>("/api/exam/finish", initData, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
  });
}

// GET /api/exam/review (backend/api/routes/exam.py, issue #22). 404s when
// the user has never finished an exam - callers surface that as an error.
export function fetchExamReview(initData: string): Promise<ExamReviewResponse> {
  return authedJson<ExamReviewResponse>("/api/exam/review", initData);
}

// POST /api/feedback (backend/api/routes/feedback.py). `context` is a short
// string naming the screen the user submitted from (e.g. "miniapp:dashboard").
export function submitFeedback(
  initData: string,
  text: string,
  context: string,
): Promise<{ ok: boolean }> {
  return authedJson<{ ok: boolean }>("/api/feedback", initData, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, context }),
  });
}

// GET /api/me/settings (backend/api/routes/settings.py, issue #16).
export function fetchSettings(initData: string): Promise<SettingsResponse> {
  return authedJson<SettingsResponse>("/api/me/settings", initData);
}

// PATCH /api/me/settings (backend/api/routes/settings.py, issue #16). Any
// subset of the settings fields; the server whitelist-validates and returns
// the updated settings.
export function patchSettings(
  initData: string,
  patch: SettingsPatch,
): Promise<SettingsResponse> {
  return authedJson<SettingsResponse>("/api/me/settings", initData, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

// GET /api/me/marks (backend/api/routes/marks.py, issue #32).
export function fetchMarks(initData: string): Promise<MarksResponse> {
  return authedJson<MarksResponse>("/api/me/marks", initData);
}

// POST /api/me/marks/{question_id} (backend/api/routes/marks.py, issue #32).
export function markQuestion(initData: string, questionId: number): Promise<{ marked: boolean }> {
  return authedJson<{ marked: boolean }>(`/api/me/marks/${questionId}`, initData, {
    method: "POST",
  });
}

// DELETE /api/me/marks/{question_id} (backend/api/routes/marks.py, issue #32).
export function unmarkQuestion(
  initData: string,
  questionId: number,
): Promise<{ marked: boolean }> {
  return authedJson<{ marked: boolean }>(`/api/me/marks/${questionId}`, initData, {
    method: "DELETE",
  });
}
