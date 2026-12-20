import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";

import { renderApp } from "@/test/render-app";
import { server } from "@/test/server";

const user = { id: "1", email: "jane@example.com", full_name: "Jane Doe", role: "customer" };

it("restores the session and renders the home page", async () => {
  server.use(
    http.post("/api/v1/auth/refresh", () =>
      HttpResponse.json({ access_token: "token", token_type: "bearer", expires_in: 600 }),
    ),
    http.get("/api/v1/users/me", ({ request }) =>
      request.headers.get("Authorization") === "Bearer token"
        ? HttpResponse.json(user)
        : new HttpResponse(null, { status: 401 }),
    ),
  );

  renderApp("/");

  expect(await screen.findByRole("heading", { name: "Welcome, Jane Doe" })).toBeInTheDocument();
});

it("asks a visitor without a session to sign in", async () => {
  server.use(http.post("/api/v1/auth/refresh", () => new HttpResponse(null, { status: 401 })));

  const { router } = renderApp("/");

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  expect(router.state.location.href).toBe("/login");
});

it("shows a not found page for an unknown URL", async () => {
  renderApp("/does-not-exist");

  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
});
