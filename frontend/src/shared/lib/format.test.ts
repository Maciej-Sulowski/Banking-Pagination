import { describe, expect, it } from "vitest";

import { formatIban, formatMoney } from "./format";

describe("formatMoney", () => {
  it.each([
    ["1234.5", "EUR", "€1,234.50"],
    ["-12.30", "EUR", "-€12.30"],
    ["0.00", "USD", "US$0.00"],
    // As a number, this would become 9,007,199,254,740,992.00.
    ["9007199254740993.01", "EUR", "€9,007,199,254,740,993.01"],
  ])("formats %s %s as %s", (amount, currency, expected) => {
    expect(formatMoney(amount, currency)).toBe(expected);
  });
});

describe("formatIban", () => {
  it("splits the number into groups of four", () => {
    expect(formatIban("GB27DEMO94506544513255")).toBe("GB27 DEMO 9450 6544 5132 55");
    expect(formatIban("NO9386011117947123")).toBe("NO93 8601 1117 9471 23");
    expect(formatIban("AB12CDEF")).toBe("AB12 CDEF");
  });
});
