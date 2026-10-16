import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useBackButton } from "./useBackButton";

function Probe({ onBack }: { onBack: (() => void) | null }) {
  useBackButton(onBack);
  return null;
}

function installBackButton(extra: Record<string, unknown> = {}) {
  const handlers = new Set<() => void>();
  const button = {
    show: vi.fn(),
    hide: vi.fn(),
    onClick: vi.fn((h: () => void) => handlers.add(h)),
    offClick: vi.fn((h: () => void) => handlers.delete(h)),
  };
  window.Telegram = { WebApp: { BackButton: button, ...extra } as never };
  return { button, handlers };
}

afterEach(() => {
  delete (window as { Telegram?: unknown }).Telegram;
});

describe("useBackButton", () => {
  it("shows the button, routes a tap to the handler, and hides it on unmount", () => {
    const { button, handlers } = installBackButton();
    const onBack = vi.fn();

    const { unmount } = render(<Probe onBack={onBack} />);
    expect(button.show).toHaveBeenCalledTimes(1);
    [...handlers].forEach((h) => h());
    expect(onBack).toHaveBeenCalledTimes(1);

    unmount();
    expect(handlers.size).toBe(0);
    expect(button.hide).toHaveBeenCalled();
  });

  it("does not stack handlers when the handler changes", () => {
    const { handlers } = installBackButton();
    const { rerender } = render(<Probe onBack={() => {}} />);
    rerender(<Probe onBack={() => {}} />);
    rerender(<Probe onBack={() => {}} />);
    expect(handlers.size).toBe(1);
  });

  it("leaves the button hidden when there is no handler", () => {
    const { button, handlers } = installBackButton();
    render(<Probe onBack={null} />);
    expect(button.show).not.toHaveBeenCalled();
    expect(handlers.size).toBe(0);
  });

  it("does nothing on a Telegram version without the Back button", () => {
    const { button } = installBackButton({ isVersionAtLeast: () => false });
    render(<Probe onBack={() => {}} />);
    expect(button.show).not.toHaveBeenCalled();
  });
});
