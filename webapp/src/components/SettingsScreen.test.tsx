import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchSettings, patchSettings } from "../api";
import { BG_COLORS } from "../bgColor";
import type { SettingsResponse } from "../types";
import { SettingsScreen } from "./SettingsScreen";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, fetchSettings: vi.fn(), patchSettings: vi.fn() };
});

const baseSettings: SettingsResponse = {
  ui_lang: "en",
  translation_lang: "none",
  show_translations: true,
  bundesland: "BW",
  reminder_time: null,
  reminder_hour_choices: [7, 8, 12, 18, 20, 21],
  auto_mark_wrong: true,
  auto_unmark_correct: true,
  bg_color: null,
};

const noop = () => {};

// jsdom serialises inline colours as rgb().
function hexToRgb(hex: string): string {
  return `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")})`;
}

beforeEach(() => {
  vi.mocked(fetchSettings).mockReset();
  vi.mocked(patchSettings).mockReset();
});

describe("SettingsScreen", () => {
  it("loads and renders the fetched settings", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("Settings")).toBeInTheDocument());
    expect(fetchSettings).toHaveBeenCalledWith("init-data");
    expect(screen.getByLabelText("Language")).toHaveValue("en");
    expect(screen.getByLabelText("Translation language")).toHaveValue("none");
    // translation language "none": nothing to show, so the toggle is off and disabled
    expect(screen.getByLabelText("Show translation on questions")).not.toBeChecked();
    expect(screen.getByLabelText("Show translation on questions")).toBeDisabled();
    expect(screen.getByLabelText("Federal state (Bundesland)")).toHaveValue("BW");
    expect(screen.getByLabelText("Daily reminder (Berlin time)")).toHaveValue("off");
    expect(screen.getByLabelText("Automatically mark wrong answers")).toBeChecked();
    expect(screen.getByLabelText("Automatically unmark once answered right")).toBeChecked();
  });

  it("enables the show-translation toggle once a real translation language is set", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, translation_lang: "ru" });

    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );

    const toggle = await screen.findByLabelText("Show translation on questions");
    expect(toggle).toBeChecked();
    expect(toggle).toBeEnabled();
  });

  it("shows an error notice when the initial fetch fails", async () => {
    vi.mocked(fetchSettings).mockRejectedValue(new Error("network error"));

    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );

    await waitFor(() => expect(screen.getByText("Couldn't load dashboard")).toBeInTheDocument());
  });

  it("PATCHes only the changed field on select change and shows the saved indicator", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bundesland: "BY" });

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() => expect(screen.getByLabelText("Federal state (Bundesland)")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Federal state (Bundesland)"), {
      target: { value: "BY" },
    });

    expect(patchSettings).toHaveBeenCalledWith("init-data", { bundesland: "BY" });
    await waitFor(() => expect(screen.getByText("Saved")).toBeInTheDocument());
    expect(screen.getByLabelText("Federal state (Bundesland)")).toHaveValue("BY");
  });

  it("shows a 'not set' placeholder for a null bundesland and only PATCHes a real pick", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, bundesland: null });
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bundesland: "BY" });

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() =>
      expect(screen.getByLabelText("Federal state (Bundesland)")).toBeInTheDocument(),
    );

    // the placeholder is selected, disabled, and nothing was PATCHed on render
    const select = screen.getByLabelText("Federal state (Bundesland)");
    expect(select).toHaveValue("");
    const placeholder = screen.getByRole("option", { name: "Not set" });
    expect(placeholder).toBeDisabled();
    expect(patchSettings).not.toHaveBeenCalled();

    fireEvent.change(select, { target: { value: "BY" } });

    expect(patchSettings).toHaveBeenCalledTimes(1);
    expect(patchSettings).toHaveBeenCalledWith("init-data", { bundesland: "BY" });
    // once server-confirmed, the placeholder is gone
    await waitFor(() => expect(select).toHaveValue("BY"));
    expect(screen.queryByRole("option", { name: "Not set" })).not.toBeInTheDocument();
  });

  it("does not change the displayed value and shows an error when a PATCH fails", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockRejectedValue(new Error("network error"));

    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() => expect(screen.getByLabelText("Federal state (Bundesland)")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Federal state (Bundesland)"), {
      target: { value: "BY" },
    });

    await waitFor(() =>
      expect(screen.getByText("Couldn't save. Please try again.")).toBeInTheDocument(),
    );
    expect(screen.getByLabelText("Federal state (Bundesland)")).toHaveValue("BW");
  });

  it("PATCHes reminder_time as null when 'Off' is selected", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, reminder_time: "08:00" });
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, reminder_time: null });

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() =>
      expect(screen.getByLabelText("Daily reminder (Berlin time)")).toHaveValue("08:00"),
    );

    fireEvent.change(screen.getByLabelText("Daily reminder (Berlin time)"), {
      target: { value: "off" },
    });

    expect(patchSettings).toHaveBeenCalledWith("init-data", { reminder_time: null });
  });

  it("calls onUiLangChange with the server-confirmed language after a ui_lang PATCH", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, ui_lang: "de" });
    const onUiLangChange = vi.fn();

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={onUiLangChange}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() => expect(screen.getByLabelText("Language")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Language"), { target: { value: "de" } });

    await waitFor(() => expect(onUiLangChange).toHaveBeenCalledWith("de"));
    // the screen itself re-renders in the new language immediately
    expect(await screen.findByText("Einstellungen")).toBeInTheDocument();
  });

  it("PATCHes auto_mark_wrong when its checkbox is toggled off", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, auto_mark_wrong: false });

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() =>
      expect(screen.getByLabelText("Automatically mark wrong answers")).toBeChecked(),
    );

    fireEvent.click(screen.getByLabelText("Automatically mark wrong answers"));

    expect(patchSettings).toHaveBeenCalledWith("init-data", { auto_mark_wrong: false });
    await waitFor(() =>
      expect(screen.getByLabelText("Automatically mark wrong answers")).not.toBeChecked(),
    );
  });

  it("PATCHes auto_unmark_correct when its checkbox is toggled off", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, auto_unmark_correct: false });

    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() =>
      expect(screen.getByLabelText("Automatically unmark once answered right")).toBeChecked(),
    );

    fireEvent.click(screen.getByLabelText("Automatically unmark once answered right"));

    expect(patchSettings).toHaveBeenCalledWith("init-data", { auto_unmark_correct: false });
    await waitFor(() =>
      expect(screen.getByLabelText("Automatically unmark once answered right")).not.toBeChecked(),
    );
  });

  it("calls onOpenFeedback when the feedback link is clicked", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    const onOpenFeedback = vi.fn();

    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
       
        onOpenFeedback={onOpenFeedback}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await waitFor(() => expect(screen.getByTestId("feedback-link")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("feedback-link"));

    expect(onOpenFeedback).toHaveBeenCalledTimes(1);
  });

  it("has no back or Done button, since Settings is a tab root", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);

    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await screen.findByRole("radiogroup", { name: "Color" });

    expect(screen.queryByText("Back to dashboard")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Done" })).not.toBeInTheDocument();
  });

  it("renders localized strings for a non-English uiLang", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, ui_lang: "de" });

    render(
      <SettingsScreen
        initData="x"
        uiLang="de"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );

    await waitFor(() => expect(screen.getByText("Einstellungen")).toBeInTheDocument());
    expect(screen.getByLabelText("Sprache")).toBeInTheDocument();
    expect(screen.getByLabelText("Bundesland")).toBeInTheDocument();
  });

  // --- background colour ------------------------------------------------------------

  function renderSettings(onBgColorChange: (key: string | null) => void = noop) {
    render(
      <SettingsScreen
        initData="init-data"
        uiLang="en"
       
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={onBgColorChange}
      />,
    );
  }

  it("renders a Color section with a Default swatch selected for a user without a colour", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    renderSettings();

    const group = await screen.findByRole("radiogroup", { name: "Color" });
    const radios = within(group).getAllByRole("radio");
    expect(radios.map((r) => r.getAttribute("aria-label"))).toEqual([
      "Default",
      "Cream",
      "Mint",
      "Sky",
      "Lavender",
      "Rose",
      "Graphite",
    ]);
    expect(screen.getByRole("radio", { name: "Default" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Mint" })).toHaveAttribute("aria-checked", "false");
  });

  it("shows the saved colour as selected", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, bg_color: "sky" });
    renderSettings();

    expect(await screen.findByRole("radio", { name: "Sky" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Default" })).toHaveAttribute("aria-checked", "false");
  });

  it("saves a tapped colour at once, marks it selected and reports it", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bg_color: "mint" });
    const onBgColorChange = vi.fn();
    renderSettings(onBgColorChange);

    fireEvent.click(await screen.findByRole("radio", { name: "Mint" }));

    expect(patchSettings).toHaveBeenCalledWith("init-data", { bg_color: "mint" });
    await waitFor(() =>
      expect(screen.getByRole("radio", { name: "Mint" })).toHaveAttribute("aria-checked", "true"),
    );
    expect(onBgColorChange).toHaveBeenCalledWith("mint");
  });

  it("saves null when Default is tapped", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, bg_color: "rose" });
    vi.mocked(patchSettings).mockResolvedValue(baseSettings);
    const onBgColorChange = vi.fn();
    renderSettings(onBgColorChange);

    fireEvent.click(await screen.findByRole("radio", { name: "Default" }));

    expect(patchSettings).toHaveBeenCalledWith("init-data", { bg_color: null });
    await waitFor(() => expect(onBgColorChange).toHaveBeenLastCalledWith(null));
  });

  it("keeps the previous colour when the save fails", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    vi.mocked(patchSettings).mockRejectedValue(new Error("network error"));
    const onBgColorChange = vi.fn();
    renderSettings(onBgColorChange);

    fireEvent.click(await screen.findByRole("radio", { name: "Rose" }));

    await waitFor(() => expect(screen.getByTestId("settings-save-status")).toHaveTextContent("Couldn't save"));
    expect(screen.getByRole("radio", { name: "Default" })).toHaveAttribute("aria-checked", "true");
    expect(onBgColorChange).toHaveBeenCalledTimes(1); // only the load report, null
    expect(onBgColorChange).toHaveBeenLastCalledWith(null);
  });

  it("reports the loaded colour so the page background matches the swatch shown", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...baseSettings, bg_color: "sky" });
    const onBgColorChange = vi.fn();
    renderSettings(onBgColorChange);

    await screen.findByRole("radiogroup", { name: "Color" });

    expect(onBgColorChange).toHaveBeenCalledWith("sky");
  });

  it("redraws the swatches in the new shade when the Telegram theme changes", async () => {
    let onThemeChanged: () => void = () => {};
    window.Telegram = {
      WebApp: {
        colorScheme: "light",
        onEvent: (_event: string, fn: () => void) => {
          onThemeChanged = fn;
        },
        offEvent: () => {},
      } as never,
    };
    const mint = BG_COLORS.find((c) => c.key === "mint")!;
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    renderSettings();
    const swatch = await screen.findByRole("radio", { name: "Mint" });
    expect(swatch.getAttribute("style")).toContain(hexToRgb(mint.light.bg));

    window.Telegram.WebApp!.colorScheme = "dark";
    act(() => onThemeChanged());

    expect(screen.getByRole("radio", { name: "Mint" }).getAttribute("style")).toContain(hexToRgb(mint.dark.bg));
    delete (window as { Telegram?: unknown }).Telegram;
  });

  it("disables the swatches while a save is in flight, so echoes cannot arrive out of order", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    let resolvePatch: (value: SettingsResponse) => void = () => {};
    vi.mocked(patchSettings).mockReturnValue(
      new Promise<SettingsResponse>((resolve) => {
        resolvePatch = resolve;
      }),
    );
    renderSettings();

    fireEvent.click(await screen.findByRole("radio", { name: "Rose" }));
    expect(screen.getByRole("radio", { name: "Mint" })).toBeDisabled();
    fireEvent.click(screen.getByRole("radio", { name: "Mint" }));
    expect(patchSettings).toHaveBeenCalledTimes(1);

    resolvePatch({ ...baseSettings, bg_color: "rose" });
    await waitFor(() => expect(screen.getByRole("radio", { name: "Mint" })).not.toBeDisabled());
    expect(screen.getByRole("radio", { name: "Rose" })).toHaveAttribute("aria-checked", "true");
  });
});

describe("SettingsScreen save confirmation", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  async function renderReady() {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    const view = render(
      <SettingsScreen
        initData="x"
        uiLang="en"
        onOpenFeedback={noop}
        onUiLangChange={noop}
        onBgColorChange={noop}
      />,
    );
    await act(async () => {});
    return view;
  }

  async function pickState(value: string) {
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Federal state (Bundesland)"), { target: { value } });
    });
  }

  const status = () => screen.getByTestId("settings-save-status");

  it("keeps the live region mounted and empty before any save", async () => {
    await renderReady();

    expect(status()).toHaveAttribute("role", "status");
    expect(status()).toHaveTextContent("");
  });

  it("hides the Saved line after about 2 seconds", async () => {
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bundesland: "BY" });
    await renderReady();

    await pickState("BY");
    expect(status()).toHaveTextContent("Saved");
    await act(async () => void vi.advanceTimersByTime(1900));
    expect(status()).toHaveTextContent("Saved");
    await act(async () => void vi.advanceTimersByTime(200));

    expect(status()).toHaveTextContent("");
  });

  it("restarts the timer on a new save", async () => {
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bundesland: "BY" });
    await renderReady();

    await pickState("BY");
    await act(async () => void vi.advanceTimersByTime(1500));
    await pickState("NW");
    await act(async () => void vi.advanceTimersByTime(1500));
    expect(status()).toHaveTextContent("Saved");
    await act(async () => void vi.advanceTimersByTime(600));

    expect(status()).toHaveTextContent("");
  });

  it("keeps the error until the next save", async () => {
    vi.mocked(patchSettings).mockRejectedValueOnce(new Error("offline"));
    await renderReady();

    await pickState("BY");
    await act(async () => void vi.advanceTimersByTime(10_000));

    expect(status()).toHaveTextContent("Couldn't save");
  });

  it("leaves no timer behind after unmount", async () => {
    vi.mocked(patchSettings).mockResolvedValue({ ...baseSettings, bundesland: "BY" });
    const { unmount } = await renderReady();
    await pickState("BY");

    unmount();

    expect(vi.getTimerCount()).toBe(0);
  });

  function deferredSave() {
    let resolve: (value: SettingsResponse) => void = () => {};
    let reject: (reason: unknown) => void = () => {};
    const promise = new Promise<SettingsResponse>((res, rej) => {
      resolve = res;
      reject = rej;
    });
    return { promise, resolve, reject };
  }

  it("keeps Saving while a newer save runs when an older one resolves late", async () => {
    const first = deferredSave();
    const second = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    await renderReady();

    await pickState("BY");
    await pickState("NW");
    await act(async () => first.resolve({ ...baseSettings, bundesland: "BY" }));
    await act(async () => void vi.advanceTimersByTime(5000));

    expect(status()).toHaveTextContent("Saving");
  });

  it("keeps the error of a newer save after an older one resolved late", async () => {
    const first = deferredSave();
    const second = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    await renderReady();

    await pickState("BY");
    await pickState("NW");
    await act(async () => first.resolve({ ...baseSettings, bundesland: "BY" }));
    await act(async () => second.reject(new Error("offline")));
    await act(async () => void vi.advanceTimersByTime(5000));

    expect(status()).toHaveTextContent("Couldn't save");
  });

  it("does not let a late older save overwrite the newer data", async () => {
    const first = deferredSave();
    const second = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    await renderReady();

    await pickState("BY");
    await pickState("NW");
    await act(async () => second.resolve({ ...baseSettings, bundesland: "NW" }));
    await act(async () => first.resolve({ ...baseSettings, bundesland: "BY" }));

    expect(screen.getByLabelText("Federal state (Bundesland)")).toHaveValue("NW");
  });

  it("arms no timer when a save resolves after unmount", async () => {
    const first = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise);
    const { unmount } = await renderReady();
    await pickState("BY");

    unmount();
    await act(async () => first.resolve({ ...baseSettings, bundesland: "BY" }));

    expect(vi.getTimerCount()).toBe(0);
  });

  async function renderWithSpies() {
    vi.mocked(fetchSettings).mockResolvedValue(baseSettings);
    const onBgColorChange = vi.fn();
    const onUiLangChange = vi.fn();
    render(
      <SettingsScreen
        initData="x"
        uiLang="en"
        onOpenFeedback={noop}
        onUiLangChange={onUiLangChange}
        onBgColorChange={onBgColorChange}
      />,
    );
    await act(async () => {});
    onBgColorChange.mockClear();
    onUiLangChange.mockClear();
    return { onBgColorChange, onUiLangChange };
  }

  it("reports the colour when a later language save answers after the colour save", async () => {
    const first = deferredSave();
    const second = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const { onBgColorChange } = await renderWithSpies();

    await act(async () => void fireEvent.click(screen.getByRole("radio", { name: "Mint" })));
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Language"), { target: { value: "de" } });
    });
    await act(async () => first.resolve({ ...baseSettings, bg_color: "mint" }));
    await act(async () => second.resolve({ ...baseSettings, bg_color: "mint", ui_lang: "de" }));

    expect(onBgColorChange).toHaveBeenLastCalledWith("mint");
  });

  it("reports the language when a later Bundesland save answers after the language save", async () => {
    const first = deferredSave();
    const second = deferredSave();
    vi.mocked(patchSettings).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const { onUiLangChange } = await renderWithSpies();

    await act(async () => {
      fireEvent.change(screen.getByLabelText("Language"), { target: { value: "de" } });
    });
    await pickState("BY");
    await act(async () => first.resolve({ ...baseSettings, ui_lang: "de" }));
    await act(async () => second.resolve({ ...baseSettings, bundesland: "BY", ui_lang: "de" }));

    expect(onUiLangChange).toHaveBeenLastCalledWith("de");
  });
});
