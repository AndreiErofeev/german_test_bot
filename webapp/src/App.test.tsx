import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import App from "./App";

describe("App outside Telegram", () => {
  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
  });

  it("shows the open-in-Telegram notice instead of crashing when initData is absent", () => {
    // jsdom never executes the external telegram-web-app.js script tag, so
    // window.Telegram is undefined here by default - this is the real
    // "standalone browser" case, not a mock standing in for it.
    render(<App />);

    expect(screen.getByTestId("open-in-telegram-notice")).toBeInTheDocument();
  });
});
