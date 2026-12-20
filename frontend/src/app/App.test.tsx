import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderApp } from "@/test/render-app";

it("renders the home page", async () => {
  renderApp("/");

  expect(await screen.findByRole("heading", { name: "Banking" })).toBeInTheDocument();
});

it("shows a not found page for an unknown URL and leads back home", async () => {
  const { router, user } = renderApp("/does-not-exist");

  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  await user.click(screen.getByRole("link", { name: "Go to the home page" }));

  expect(await screen.findByRole("heading", { name: "Banking" })).toBeInTheDocument();
  expect(router.state.location.pathname).toBe("/");
});
