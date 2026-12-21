import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { jane, mockAuthServer } from "@/test/auth-server";
import { renderApp } from "@/test/render-app";

it("restores the session and renders the home page", async () => {
  mockAuthServer(jane);

  renderApp("/");

  expect(await screen.findByRole("heading", { name: "Welcome, Jane Doe" })).toBeInTheDocument();
});

it("asks a visitor without a session to sign in", async () => {
  mockAuthServer();

  const { router } = renderApp("/");

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  expect(router.state.location.href).toBe("/login");
});

it("shows a not found page for an unknown URL", async () => {
  renderApp("/does-not-exist");

  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
});
