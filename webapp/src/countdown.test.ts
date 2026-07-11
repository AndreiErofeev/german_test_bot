import { describe, expect, it } from "vitest";
import { formatCountdown, msUntil } from "./countdown";

describe("formatCountdown", () => {
  it("formats whole minutes and seconds as MM:SS", () => {
    expect(formatCountdown(60 * 60 * 1000)).toBe("60:00");
    expect(formatCountdown(90 * 1000)).toBe("01:30");
    expect(formatCountdown(5 * 1000)).toBe("00:05");
  });

  it("floors partial seconds", () => {
    expect(formatCountdown(1999)).toBe("00:01");
  });

  it("clamps zero and negative remaining time to 00:00", () => {
    expect(formatCountdown(0)).toBe("00:00");
    expect(formatCountdown(-5000)).toBe("00:00");
  });
});

describe("msUntil", () => {
  it("returns the positive difference to a future expiry", () => {
    const now = new Date("2026-07-11T12:00:00Z");
    const expiresAt = "2026-07-11T13:00:00+00:00";

    expect(msUntil(expiresAt, now)).toBe(60 * 60 * 1000);
  });

  it("clamps to 0 once expiry is in the past", () => {
    const now = new Date("2026-07-11T13:05:00Z");
    const expiresAt = "2026-07-11T13:00:00+00:00";

    expect(msUntil(expiresAt, now)).toBe(0);
  });
});
