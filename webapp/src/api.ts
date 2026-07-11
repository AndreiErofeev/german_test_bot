import type { DashboardResponse } from "./types";

// GET /api/me/dashboard, authed via Telegram initData (backend/api/auth.py).
export async function fetchDashboard(initData: string): Promise<DashboardResponse> {
  const response = await fetch("/api/me/dashboard", {
    headers: { Authorization: `tma ${initData}` },
  });
  if (!response.ok) {
    throw new Error(`dashboard request failed: ${response.status}`);
  }
  return (await response.json()) as DashboardResponse;
}
