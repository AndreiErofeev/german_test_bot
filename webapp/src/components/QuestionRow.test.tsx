import { render } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { stringsFor } from "../i18n";
import { QuestionRow } from "./QuestionRow";

const strings = stringsFor("en");

it("does not render again when its props are unchanged", () => {
  // The row reads its circles label while it renders, so a read counts a render.
  const reads = vi.fn(() => "Learned");
  const counting = { ...strings, get circlesLearned() { return reads(); } };
  const onOpen = vi.fn();
  const row = () => (
    <QuestionRow index={3} label="General #3" preview="Text" streak={3} lastWrong={false} strings={counting} onOpen={onOpen} />
  );

  const { rerender } = render(row());
  const afterFirst = reads.mock.calls.length;
  rerender(row());
  rerender(row());

  expect(afterFirst).toBeGreaterThan(0);
  expect(reads).toHaveBeenCalledTimes(afterFirst);
});

it("renders again when its circles change", () => {
  const onOpen = vi.fn();
  const { rerender, getByRole } = render(
    <QuestionRow index={3} label="General #3" preview="Text" streak={0} lastWrong={false} strings={strings} onOpen={onOpen} />,
  );
  rerender(
    <QuestionRow index={3} label="General #3" preview="Text" streak={3} lastWrong={false} strings={strings} onOpen={onOpen} />,
  );

  expect(getByRole("button")).toHaveAccessibleName("General #3. Text. Learned");
});
