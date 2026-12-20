import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/errors";

import { createQueryClient } from "./query-client";

describe("query retries", () => {
  it.each([
    { name: "a 404 response", error: apiError(404), calls: 1 },
    { name: "a 503 response", error: apiError(503), calls: 3 },
    { name: "a network error", error: new TypeError("Failed to fetch"), calls: 3 },
  ])("calls the API $calls time(s) for $name", async ({ error, calls }) => {
    // A mock function stands in for the API: it records its calls and returns what we tell it to.
    const queryFn = vi.fn().mockRejectedValue(error);

    await expect(
      createQueryClient().query({ queryKey: ["test"], queryFn, retryDelay: 0 }),
    ).rejects.toBe(error);

    expect(queryFn).toHaveBeenCalledTimes(calls);
  });
});

function apiError(status: number) {
  return new ApiError({ type: "about:blank", title: "Error", status });
}
