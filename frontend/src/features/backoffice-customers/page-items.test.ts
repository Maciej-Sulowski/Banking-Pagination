import { expect, it } from "vitest";

import { getPageItems } from "./page-items";

it.each([
  [1, 1, [1]],
  [1, 2, [1, 2]],
  [2, 3, [1, 2, 3]],
  [1, 10, [1, 2, null, 10]],
  [4, 10, [1, 2, 3, 4, 5, null, 10]],
  [5, 10, [1, null, 4, 5, 6, null, 10]],
  [10, 10, [1, null, 9, 10]],
  // A gap never hides a single page.
  [3, 5, [1, 2, 3, 4, 5]],
])("page %i of %i shows %j", (current, last, expected) => {
  expect(getPageItems(current, last)).toEqual(expected);
});
