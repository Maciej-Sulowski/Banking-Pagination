import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { server } from "@/test/server";

import { apiClient } from "./client";
import { ApiError } from "./errors";
import { unwrap } from "./unwrap";

const ME_URL = "/api/v1/users/me";

async function catchError(promise: Promise<unknown>) {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("Expected the call to fail");
}

describe("unwrap", () => {
  it("returns the data of a successful response", async () => {
    const user = { id: "1", email: "jane@example.com", full_name: "Jane", role: "customer" };
    server.use(http.get(ME_URL, () => HttpResponse.json(user)));

    await expect(unwrap(apiClient.GET(ME_URL))).resolves.toEqual(user);
  });

  it("resolves for a response without a body", async () => {
    server.use(http.post("/api/v1/auth/logout", () => new HttpResponse(null, { status: 204 })));

    await expect(unwrap(apiClient.POST("/api/v1/auth/logout"))).resolves.toBeUndefined();
  });

  it("throws the problem details and retry delay of an error response", async () => {
    server.use(
      http.get(ME_URL, () =>
        HttpResponse.json(
          { type: "urn:problem:too-many-requests", title: "Too many requests", status: 429 },
          {
            status: 429,
            headers: { "Content-Type": "application/problem+json", "Retry-After": "42" },
          },
        ),
      ),
    );

    const error = await catchError(unwrap(apiClient.GET(ME_URL)));

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      message: "Too many requests",
      status: 429,
      retryAfterSeconds: 42,
      problem: { type: "urn:problem:too-many-requests" },
    });
  });

  it.each([
    ["an HTML page", "<h1>Bad gateway</h1>"],
    ["no body", null],
    ["unrelated JSON", "[]"],
  ])("throws a generic problem when a proxy answers with %s", async (_, body) => {
    server.use(
      http.get(
        ME_URL,
        () =>
          new HttpResponse(body, {
            status: 502,
            headers: { "Content-Length": String(body?.length ?? 0) },
          }),
      ),
    );

    const error = await catchError(unwrap(apiClient.GET(ME_URL)));

    expect(error).toMatchObject({ status: 502, problem: { type: "about:blank" } });
  });

  it("rejects when the request is aborted", async () => {
    server.use(http.get(ME_URL, () => HttpResponse.json({})));
    const controller = new AbortController();
    controller.abort();

    const error = await catchError(unwrap(apiClient.GET(ME_URL, { signal: controller.signal })));

    expect(error).toMatchObject({ name: "AbortError" });
  });
});
