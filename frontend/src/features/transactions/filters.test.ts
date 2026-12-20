import { describe, expect, it } from "vitest";

import { filtersSchema, toApiParams } from "./filters";

describe("filtersSchema", () => {
  it("keeps valid filters", () => {
    const filters = { direction: "incoming", from: "2026-05-01", to: "2026-05-31" };

    expect(filtersSchema.parse(filters)).toEqual(filters);
  });

  it.each(["", "yesterday", "2026-02-30", "0002-05-01", "9999-12-31", 20260501])(
    "ignores the invalid date %j",
    (from) => {
      expect(filtersSchema.parse({ from, direction: "outgoing" })).toEqual({
        direction: "outgoing",
      });
    },
  );
});

// The tests run in the Europe/Warsaw time zone.
describe("toApiParams", () => {
  it("covers whole days in the user's time zone", () => {
    expect(toApiParams({ from: "2026-05-01", to: "2026-05-01" })).toEqual({
      booked_from: "2026-04-30T22:00:00.000Z",
      booked_before: "2026-05-01T22:00:00.000Z",
    });
  });

  it("handles the day on which the clocks change", () => {
    // 29 March 2026 has 23 hours.
    expect(toApiParams({ from: "2026-03-29", to: "2026-03-29" })).toEqual({
      booked_from: "2026-03-28T23:00:00.000Z",
      booked_before: "2026-03-29T22:00:00.000Z",
    });
  });

  it("leaves out filters that are not set", () => {
    expect(toApiParams({})).toEqual({});
  });
});
