import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";

import { apiClient } from "@/shared/api/client";
import { unwrap } from "@/shared/api/unwrap";
import { jane, mockAuthServer, PASSWORD, problem } from "@/test/auth-server";
import { server } from "@/test/server";

import { createAuthMiddleware } from "./auth-middleware";
import { createSession, type Session } from "./session";

const getMe = () => unwrap(apiClient.GET("/api/v1/users/me"));

function setup(api = mockAuthServer(jane)) {
  const session = createSession();
  const middleware = createAuthMiddleware(session);
  apiClient.use(middleware);
  onTestFinished(() => {
    apiClient.eject(middleware);
    session.close();
  });
  const onChange = vi.fn();
  session.subscribe(onChange);
  return { api, session, onChange };
}

describe("access token", () => {
  let context: { api: ReturnType<typeof mockAuthServer>; session: Session; onChange: () => void };
  beforeEach(() => {
    context = setup();
  });

  it("is requested once for concurrent calls after a page load", async () => {
    await expect(Promise.all([getMe(), getMe(), getMe()])).resolves.toEqual([jane, jane, jane]);

    expect(context.api.refreshCalls).toBe(1);
  });

  it("is renewed once when several requests find it expired", async () => {
    await getMe();
    context.api.tokens.clear();

    await expect(Promise.all([getMe(), getMe(), getMe()])).resolves.toEqual([jane, jane, jane]);

    expect(context.api.refreshCalls).toBe(2);
  });

  it("is not renewed again for a late rejection of the old token", async () => {
    await getMe();
    const oldToken = await context.session.getAccessToken();
    context.api.tokens.clear();
    await getMe();

    const token = await context.session.replaceToken(oldToken ?? "");

    expect(token).not.toBe(oldToken);
    expect(context.api.refreshCalls).toBe(2);
  });

  it("is never written to web storage", async () => {
    // A spy watches the real method: it records calls without changing what the method does.
    const setItem = vi.spyOn(Storage.prototype, "setItem");

    await context.session.login({ email: jane.email, password: PASSWORD });
    await getMe();

    expect(setItem).not.toHaveBeenCalled();
  });
});

describe("retry after an expired token", () => {
  it("sends the request body again", async () => {
    const { api, session } = setup();
    await session.getAccessToken();
    api.tokens.clear();
    const bodies: unknown[] = [];
    server.use(
      http.post("/api/v1/example", async ({ request }) => {
        bodies.push(await request.json());
        const token = request.headers.get("Authorization")?.replace("Bearer ", "") ?? "";
        return api.tokens.has(token) ? HttpResponse.json({}) : problem(401);
      }),
    );

    // @ts-expect-error -- no real endpoint with a body needs a token yet
    const result = await apiClient.POST("/api/v1/example", { body: { amount: "10.00" } });

    expect(result.response.status).toBe(200);
    expect(bodies).toEqual([{ amount: "10.00" }, { amount: "10.00" }]);
  });

  it("gives up after one retry", async () => {
    const { api } = setup();
    const onRequest = vi.fn(() => problem(401));
    server.use(http.get("/api/v1/users/me", onRequest));

    await expect(getMe()).rejects.toMatchObject({ status: 401 });

    expect(onRequest).toHaveBeenCalledTimes(2);
    expect(api.refreshCalls).toBe(2);
  });
});

describe("end of the session", () => {
  it("is reported once when the refresh token is rejected", async () => {
    const { api, session, onChange } = setup();
    await getMe();
    api.tokens.clear();
    api.sessionUser = undefined;

    const results = await Promise.allSettled([getMe(), getMe()]);

    expect(results.map((result) => result.status)).toEqual(["rejected", "rejected"]);
    expect(onChange).toHaveBeenCalledExactlyOnceWith("expired");
    await expect(session.getAccessToken()).resolves.toBeUndefined();
  });

  it.each([
    ["a server error", () => problem(503)],
    ["a network failure", () => HttpResponse.error()],
  ])("is not assumed after %s", async (_, respond) => {
    const { api, onChange } = setup();
    await getMe();
    api.tokens.clear();
    server.use(http.post("/api/v1/auth/refresh", respond, { once: true }));

    await expect(getMe()).rejects.toThrow();
    expect(onChange).not.toHaveBeenCalled();

    await expect(getMe()).resolves.toEqual(jane);
  });

  it("does not happen when the API cannot process the logout", async () => {
    const { session, onChange } = setup();
    await getMe();
    server.use(http.post("/api/v1/auth/logout", () => HttpResponse.error()));

    await expect(session.logout()).rejects.toThrow();

    expect(onChange).not.toHaveBeenCalled();
    await expect(getMe()).resolves.toEqual(jane);
  });
});

describe("several tabs", () => {
  it("sends refreshes through a lock shared by all tabs", async () => {
    // jsdom has no Web Locks, so a mock stands in and lets us see how it is used.
    const request = vi.fn((_name: string, task: () => Promise<unknown>) => task());
    Object.defineProperty(navigator, "locks", { configurable: true, value: { request } });
    onTestFinished(() => {
      Reflect.deleteProperty(navigator, "locks");
    });
    const { session } = setup();

    await session.getAccessToken();

    expect(request).toHaveBeenCalledExactlyOnceWith("auth-session", expect.any(Function));
  });

  it("drops the token when the user changes in another tab", async () => {
    const { session, onChange } = setup();
    const oldToken = await session.getAccessToken();
    const otherTab = createSession();
    onTestFinished(() => {
      otherTab.close();
    });

    await otherTab.logout();

    await vi.waitFor(() => {
      expect(onChange).toHaveBeenCalledExactlyOnceWith("changed-in-another-tab");
    });
    await expect(session.getAccessToken()).resolves.toBeUndefined();
    expect(oldToken).toBeDefined();
  });
});
