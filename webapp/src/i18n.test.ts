import { describe, expect, it } from "vitest";
import { STRINGS, UI_LANGS, stringsFor } from "./i18n";

describe("i18n completeness", () => {
  const referenceKeys = Object.keys(STRINGS.de).sort();

  it("defines an entry for every UI language", () => {
    expect(Object.keys(STRINGS).sort()).toEqual([...UI_LANGS].sort());
  });

  it.each(UI_LANGS)("%s has the same keys as the German reference, all non-empty", (lang) => {
    const keys = Object.keys(STRINGS[lang]).sort();
    expect(keys).toEqual(referenceKeys);
    for (const key of keys) {
      const value = STRINGS[lang][key as keyof (typeof STRINGS)["de"]];
      expect(value.length).toBeGreaterThan(0);
    }
  });

  it("falls back to German for an unknown language", () => {
    expect(stringsFor("fr")).toBe(STRINGS.de);
    expect(stringsFor(null)).toBe(STRINGS.de);
    expect(stringsFor(undefined)).toBe(STRINGS.de);
  });

  it("resolves a known language directly", () => {
    expect(stringsFor("ru")).toBe(STRINGS.ru);
  });

  it.each(UI_LANGS)("%s: the exam's Previous is not the Back label, and the rules name it", (lang) => {
    const strings = STRINGS[lang];
    expect(strings.examPreviousButton).not.toBe(strings.backButton);
    expect(strings.examFramingRules).toContain(strings.examPreviousButton);
  });

  it.each(UI_LANGS)("%s: the generic error is not the dashboard error", (lang) => {
    const strings = STRINGS[lang];
    expect(strings.genericErrorTitle).not.toBe(strings.errorTitle);
    expect(strings.genericErrorBody).not.toBe(strings.errorBody);
  });
});
