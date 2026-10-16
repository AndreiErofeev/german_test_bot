import { useEffect } from "react";
import { getBackButton } from "./telegram";

/**
 * Shows Telegram's Back button while `onBack` is set and calls it on a tap; hides it otherwise.
 * Returns whether the client has the button at all.
 */
export function useBackButton(onBack: (() => void) | null): boolean {
  useEffect(() => {
    const button = getBackButton();
    if (!button || !onBack) return;
    button.onClick(onBack);
    button.show();
    return () => {
      button.offClick(onBack);
      button.hide();
    };
  }, [onBack]);
  return getBackButton() !== undefined;
}
