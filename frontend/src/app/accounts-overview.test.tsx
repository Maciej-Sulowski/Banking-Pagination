import { screen, within } from "@testing-library/react";
import { http } from "msw";
import { describe, expect, it } from "vitest";

import { bob, jane, mockAuthServer, problem } from "@/test/auth-server";
import { renderApp } from "@/test/render-app";
import { server } from "@/test/server";

describe("accounts overview", () => {
  it("shows every account with its balance", async () => {
    mockAuthServer(jane);
    renderApp();

    const [main, travel] = await screen.findAllByRole("listitem");

    expect(main).toHaveTextContent("Main account");
    expect(main).toHaveTextContent("GB27 DEMO 9450 6544 5132 55");
    expect(main).toHaveTextContent("€1,234.50");
    expect(travel).toHaveTextContent("US$0.00");
  });

  it("says so when there are no accounts", async () => {
    mockAuthServer(bob);
    renderApp();

    expect(await screen.findByText("You have no accounts yet.")).toBeInTheDocument();
  });

  it("offers a retry inside the layout when loading fails", async () => {
    mockAuthServer(jane);
    server.use(http.get("/api/v1/accounts", () => problem(403), { once: true }));
    const { user } = renderApp();

    const main = await screen.findByRole("main");
    await user.click(await within(main).findByRole("button", { name: "Try again" }));

    expect(await within(main).findByText("Main account")).toBeInTheDocument();
  });
});
