// Display-only exam countdown formatting (issue #11). The server's
// `is_expired` (backend/core/exam.py) is the sole authority on the 60-minute
// limit; this is purely cosmetic - a client clock skew never rejects or
// accepts an answer.

// Milliseconds remaining until `expiresAt`, clamped to 0 (never negative).
export function msUntil(expiresAt: string, now: Date): number {
  return Math.max(0, new Date(expiresAt).getTime() - now.getTime());
}

// "MM:SS", floor-rounded, clamped at "00:00" for zero/negative input.
export function formatCountdown(msRemaining: number): string {
  const totalSeconds = Math.max(0, Math.floor(msRemaining / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}
