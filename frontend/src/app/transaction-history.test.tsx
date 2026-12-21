import { act, screen, waitFor, within } from "@testing-library/react";
import { delay, http } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { jane, mockAuthServer, problem } from "@/test/auth-server";
import { renderApp } from "@/test/render-app";
import { server } from "@/test/server";
import { buildTransactions, mockTransactions } from "@/test/transactions-server";

const ACCOUNT_URL = "/accounts/11111111-4f89-41d3-9a0c-0305e82c3301";
const ROW_HEIGHT = 70;

function scrollTo(y: number) {
  act(() => {
    window.scrollY = y;
    window.dispatchEvent(new Event("scroll"));
  });
}

beforeEach(() => {
  mockAuthServer(jane);
  window.scrollY = 0;
  // jsdom has no layout, and without a height every row would count as visible.
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(ROW_HEIGHT);
});

describe("transaction history", () => {
  it("opens from the accounts overview", async () => {
    mockTransactions(buildTransactions(2));
    const { user } = renderApp();

    await user.click(await screen.findByRole("link", { name: "Main account" }));

    const list = await screen.findByRole("list", { name: "Transactions" });
    expect(screen.getByRole("heading", { name: "Main account" })).toBeInTheDocument();
    const [outgoing, incoming] = within(list).getAllByRole("listitem");
    expect(outgoing).toHaveTextContent("Shop 1");
    expect(outgoing).toHaveTextContent("-€12.30");
    // 12:00 in UTC
    expect(outgoing).toHaveTextContent("1 May 2026, 14:00");
    expect(incoming).toHaveTextContent("+€2,500.00");
    expect(screen.getByText("No more transactions.")).toBeInTheDocument();
  });

  it("loads the next page near the end and renders only the visible rows", async () => {
    const requests = mockTransactions(buildTransactions(120));
    renderApp(ACCOUNT_URL);
    await screen.findByText("Shop 1");
    expect(requests).toEqual([{}]);
    expect(screen.getAllByRole("listitem").length).toBeLessThan(40);

    scrollTo(45 * ROW_HEIGHT);
    expect(await screen.findByText("Shop 52")).toBeInTheDocument();
    scrollTo(110 * ROW_HEIGHT);
    expect(await screen.findByText("Shop 120")).toBeInTheDocument();

    expect(requests).toEqual([{}, { cursor: "after-50" }, { cursor: "after-100" }]);
    expect(screen.queryByText("Shop 1")).not.toBeInTheDocument();
    expect(screen.getAllByRole("listitem").length).toBeLessThan(40);
    expect(screen.getByText("No more transactions.")).toBeInTheDocument();
  });

  it("keeps the loaded rows and waits for the user when the next page fails", async () => {
    const requests = mockTransactions(buildTransactions(60));
    const { user } = renderApp(ACCOUNT_URL);
    await screen.findByText("Shop 1");
    let broken = true;
    let failures = 0;
    server.use(
      http.get("/api/v1/accounts/:accountId/transactions", async () => {
        failures += broken ? 1 : 0;
        // An instant response would hide the loading state, and with it a loop of requests.
        await delay(10);
        return broken ? problem(400) : undefined;
      }),
    );
    const retry = () => screen.findByRole("button", { name: "Try again" });

    scrollTo(45 * ROW_HEIGHT);
    await user.click(await retry());
    await retry();
    expect(screen.getByText("Shop 50")).toBeInTheDocument();
    // Long enough for such a loop to show up.
    await new Promise((resolve) => setTimeout(resolve, 100));
    // One request from scrolling and one from the button.
    expect(failures).toBe(2);
    broken = false;
    await user.click(await retry());

    expect(await screen.findByText("Shop 51")).toBeInTheDocument();
    expect(requests).toEqual([{}, { cursor: "after-50" }]);
  });

  it("keeps filters in the URL and sends them to the API", async () => {
    const requests = mockTransactions(buildTransactions(1));
    const { router, user } = renderApp(ACCOUNT_URL);

    await user.selectOptions(await screen.findByLabelText("Direction"), "Outgoing");
    await user.type(screen.getByLabelText("From"), "2026-05-01");
    await user.type(screen.getByLabelText("To"), "2026-05-01");
    await user.click(screen.getByRole("button", { name: "Apply" }));

    await waitFor(() => {
      expect(router.state.location.search).toEqual({
        direction: "outgoing",
        from: "2026-05-01",
        to: "2026-05-01",
      });
    });
    expect(requests.at(-1)).toEqual({
      direction: "outgoing",
      booked_from: "2026-04-30T22:00:00.000Z",
      booked_before: "2026-05-01T22:00:00.000Z",
    });

    await user.click(screen.getByRole("button", { name: "Clear" }));
    await waitFor(() => {
      expect(screen.getByLabelText("From")).toHaveValue("");
    });
    expect(router.state.location.href).toBe(ACCOUNT_URL);
  });

  it("ignores malformed filters in the URL", async () => {
    const requests = mockTransactions([]);
    renderApp(`${ACCOUNT_URL}?direction=sideways&from=yesterday&to=2026-05-01`);

    expect(await screen.findByText("No transactions found.")).toBeInTheDocument();
    expect(requests).toEqual([{ booked_before: "2026-05-01T22:00:00.000Z" }]);
  });

  it("shows a not found page for an account of someone else", async () => {
    const requests = mockTransactions(buildTransactions(1));
    renderApp("/accounts/99999999-4f89-41d3-9a0c-0305e82c3301");

    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(requests).toEqual([]);
  });
});
