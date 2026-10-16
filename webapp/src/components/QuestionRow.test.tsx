import { render } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { QuestionRow } from "./QuestionRow";

it("does not render again when its props are unchanged", () => {
  // The row reads the label text while it renders, so a read counts a render.
  const reads = vi.fn(() => "Learned");
  const statusLabel = { toString: reads } as unknown as string;
  const onOpen = vi.fn();
  const row = () => (
    <QuestionRow index={3} label="General #3" preview="Text" status="learned" statusLabel={statusLabel} onOpen={onOpen} />
  );

  const { rerender } = render(row());
  const afterFirst = reads.mock.calls.length;
  rerender(row());
  rerender(row());

  expect(afterFirst).toBeGreaterThan(0);
  expect(reads).toHaveBeenCalledTimes(afterFirst);
});

it("renders again when its status changes", () => {
  const onOpen = vi.fn();
  const { rerender, getByRole } = render(
    <QuestionRow index={3} label="General #3" preview="Text" status="not_seen" statusLabel="Not seen" onOpen={onOpen} />,
  );
  rerender(
    <QuestionRow index={3} label="General #3" preview="Text" status="learned" statusLabel="Learned" onOpen={onOpen} />,
  );

  expect(getByRole("button")).toHaveAccessibleName("General #3. Text. Learned");
});
