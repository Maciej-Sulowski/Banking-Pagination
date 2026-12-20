import { describe, expect, it } from "vitest";

import { getRedirectTarget } from "./redirect-target";

describe("getRedirectTarget", () => {
  it.each(["/", "/accounts/1?from=2026-01-01#latest"])("keeps the internal path %s", (path) => {
    expect(getRedirectTarget(path)).toBe(path);
  });

  it.each([
    undefined,
    "",
    "accounts",
    "https://evil.example",
    "//evil.example",
    "//evil.example/accounts",
    "/.//evil.example",
    "/accounts/..//evil.example",
    "/\\evil.example",
    "/\t/evil.example",
    "javascript:alert(1)",
  ])("replaces %j with the home page", (value) => {
    expect(getRedirectTarget(value)).toBe("/");
  });
});
