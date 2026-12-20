import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { bob, jane, mockAuthServer, PASSWORD, problem } from "@/test/auth-server";
import { renderApp } from "@/test/render-app";
import { server } from "@/test/server";

type User = ReturnType<typeof renderApp>["user"];

const findHeading = (name: string) => screen.findByRole("heading", { name });

async function signIn(user: User, email: string, password = PASSWORD) {
  await user.type(await screen.findByLabelText("Email"), email);
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("signing in", () => {
  it("returns to the page the visitor asked for", async () => {
    mockAuthServer();
    const { router, user } = renderApp("/?tab=recent");
    expect(await findHeading("Sign in")).toBeInTheDocument();

    await signIn(user, jane.email);

    expect(await findHeading("Welcome, Jane Doe")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/?tab=recent");
  });

  it("explains wrong credentials and accepts a second attempt", async () => {
    mockAuthServer();
    const { user } = renderApp("/login");

    await signIn(user, jane.email, "wrong");
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
    await user.clear(screen.getByLabelText("Email"));
    await user.clear(screen.getByLabelText("Password"));
    await signIn(user, jane.email);

    expect(await findHeading("Welcome, Jane Doe")).toBeInTheDocument();
  });

  it("does not follow a link to another site", async () => {
    mockAuthServer(jane);
    const { router } = renderApp(`/login?redirect=${encodeURIComponent("//evil.example")}`);

    expect(await findHeading("Welcome, Jane Doe")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/");
  });

  it("shows the form even if the API cannot be reached", async () => {
    server.use(http.post("/api/v1/auth/refresh", () => HttpResponse.error()));
    renderApp("/login");

    expect(await findHeading("Sign in")).toBeInTheDocument();
  });
});

describe("signing out", () => {
  it("opens a clean login page and removes the user's data", async () => {
    mockAuthServer(jane);
    const { queryClient, router, user } = renderApp("/?tab=recent");

    await user.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await findHeading("Sign in")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/login");
    expect(queryClient.getQueryCache().getAll()).toEqual([]);
  });

  it("does not show the previous user's data to the next one", async () => {
    mockAuthServer(jane);
    const { user } = renderApp();
    await user.click(await screen.findByRole("button", { name: "Sign out" }));

    await signIn(user, bob.email);

    expect(await findHeading("Welcome, Bob Smith")).toBeInTheDocument();
    expect(screen.queryByText("Jane Doe")).not.toBeInTheDocument();
  });

  it("says so when it fails, and keeps the user signed in", async () => {
    mockAuthServer(jane);
    server.use(http.post("/api/v1/auth/logout", () => HttpResponse.error()));
    const { user } = renderApp();

    await user.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("You are still signed in.");
    expect(await findHeading("Welcome, Jane Doe")).toBeInTheDocument();
  });
});

describe("protected pages", () => {
  it("lead to the login page when the account is deactivated", async () => {
    const api = mockAuthServer(jane);
    const { queryClient, router } = renderApp("/?tab=recent");
    await findHeading("Welcome, Jane Doe");

    api.tokens.clear();
    api.sessionUser = undefined;
    await queryClient.invalidateQueries();
    await router.invalidate();

    expect(await findHeading("Sign in")).toBeInTheDocument();
    expect(router.state.location.search).toEqual({ redirect: "/?tab=recent" });
  });

  it("offer a retry when the API is down, without signing out", async () => {
    const api = mockAuthServer(jane);
    server.use(http.post("/api/v1/auth/refresh", () => problem(503), { once: true }));
    const { user } = renderApp();

    expect(await findHeading("Something went wrong")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await findHeading("Welcome, Jane Doe")).toBeInTheDocument();
    await waitFor(() => {
      expect(api.refreshCalls).toBe(1);
    });
  });
});
