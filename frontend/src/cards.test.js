import { expect, test } from "vitest";
import { idsFor, withIds } from "./cards";

test("card ids survive other cards being played", () => {
  const before = withIds([3, 5, 5, 9]).map((c) => c.id);
  const after = withIds([5, 5, 9]).map((c) => c.id);
  expect(before).toEqual(["9-1", "5-2", "5-1", "3-1"]);
  expect(after).toEqual(["9-1", "5-2", "5-1"]);
});

test("finds the ids that make up a play", () => {
  expect(idsFor([9, 5, 5])).toEqual(new Set(["5-1", "5-2", "9-1"]));
});
