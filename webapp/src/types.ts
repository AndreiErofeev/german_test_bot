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
}
