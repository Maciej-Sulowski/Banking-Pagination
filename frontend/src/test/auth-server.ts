import { http, HttpResponse } from "msw";

import type { CurrentUser } from "@/features/auth/api";

import { server } from "./server";

export const jane: CurrentUser = {
  id: "3f2504e0-4f89-41d3-9a0c-0305e82c3301",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role: "customer",
};

export const bob: CurrentUser = {
  id: "9a0c0305-4f89-41d3-9a0c-3f2504e0e82c",
  email: "bob@example.com",
  full_name: "Bob Smith",
  role: "customer",
};

export const PASSWORD = "correct horse battery staple";

export function problem(status: number, type = "about:blank") {
  return HttpResponse.json(
    { type, title: "Title from the API", status },
    { status, headers: { "Content-Type": "application/problem+json" } },
  );
}

/**
 * Register handlers that behave like the real authentication endpoints.
 *
 * Tests change the returned state directly, for example to expire a token.
 */
export function mockAuthServer(signedInUser?: CurrentUser) {
  const state = {
    /** Owner of the refresh cookie. */
    sessionUser: signedInUser,
    /** Access tokens the API accepts, with their owners. */
    tokens: new Map<string, CurrentUser>(),
    refreshCalls: 0,
  };
  let issued = 0;

  function issueToken(user: CurrentUser) {
    const token = `token-${String(++issued)}`;
    state.sessionUser = user;
    state.tokens.set(token, user);
    return HttpResponse.json({ access_token: token, token_type: "bearer", expires_in: 600 });
  }

  server.use(
    http.post<never, { email: string; password: string }>(
      "/api/v1/auth/login",
      async ({ request }) => {
        const { email, password } = await request.json();
        const user = [jane, bob].find((candidate) => candidate.email === email);
        return user && password === PASSWORD
          ? issueToken(user)
          : problem(401, "urn:problem:invalid-credentials");
      },
    ),
    http.post("/api/v1/auth/refresh", () => {
      state.refreshCalls += 1;
      return state.sessionUser
        ? issueToken(state.sessionUser)
        : problem(401, "urn:problem:invalid-refresh-token");
    }),
    http.post("/api/v1/auth/logout", () => {
      state.sessionUser = undefined;
      return new HttpResponse(null, { status: 204 });
    }),
    http.get("/api/v1/users/me", ({ request }) => {
      const token = request.headers.get("Authorization")?.replace("Bearer ", "");
      const user = token === undefined ? undefined : state.tokens.get(token);
      return user ? HttpResponse.json(user) : problem(401, "urn:problem:invalid-access-token");
    }),
  );

  return state;
}
