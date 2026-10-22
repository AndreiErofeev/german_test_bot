// "Review reached" per exam session, kept on the device. Storage can be
// missing or throw (private mode, blocked site data); then the flag lives
// only as long as the screen.
const key = (sessionId: number) => `exam-review-reached:${sessionId}`;

/** Whether this device has seen the review screen of the exam session. */
export function hasReachedReview(sessionId: number): boolean {
  try {
    return localStorage.getItem(key(sessionId)) === "1";
  } catch {
    return false;
  }
}

/** Records on this device that the exam session's review screen was reached. */
export function markReviewReached(sessionId: number): void {
  try {
    localStorage.setItem(key(sessionId), "1");
  } catch {
    // Not stored; the screen still keeps it in memory.
  }
}
