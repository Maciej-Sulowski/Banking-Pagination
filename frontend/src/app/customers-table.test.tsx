import { screen, waitFor, within } from "@testing-library/react";
import { delay, http } from "msw";
import { beforeEach, describe, expect, it } from "vitest";

import { jane, mockAuthServer, problem, staff } from "@/test/auth-server";
import { buildCustomers, mockCustomers } from "@/test/customers-server";
import { renderApp } from "@/test/render-app";
import { server } from "@/test/server";

const findRow = (name: string) => screen.findByRole("row", { name: new RegExp(name) });
const requestedPages = (api: ReturnType<typeof mockCustomers>) =>
  api.requests.map(({ page }) => Number(page));

describe("access", () => {
  it("opens the customers table for staff", async () => {
    mockAuthServer(staff);
    mockCustomers(buildCustomers(1));
    const { router } = renderApp("/");

    expect(await findRow("Customer 001")).toHaveTextContent("2 May 2026");
    expect(router.state.location.href).toBe("/customers");
  });

  it("hides the page from customers", async () => {
    mockAuthServer(jane);
    const api = mockCustomers(buildCustomers(1));
    renderApp("/customers");

    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(api.requests).toEqual([]);
  });
});

describe("pages", () => {
  beforeEach(() => {
    mockAuthServer(staff);
  });

  it("follow the URL in both directions", async () => {
    mockCustomers(buildCustomers(45));
    const { router, user } = renderApp("/customers?page=2");

    expect(await findRow("Customer 021")).toBeInTheDocument();
    expect(screen.getByText("21–40 of 45 customers")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Page 2" })).toHaveAttribute("aria-current", "page");

    await user.click(screen.getByRole("link", { name: "Next" }));
    expect(await findRow("Customer 045")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/customers?page=3");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    router.history.back();
    expect(await findRow("Customer 021")).toBeInTheDocument();
  });

  it("loads the next page in advance", async () => {
    const api = mockCustomers(buildCustomers(45));
    renderApp("/customers");

    await findRow("Customer 001");
    await waitFor(() => {
      expect(requestedPages(api)).toEqual([1, 2]);
    });
  });

  it("keeps the current rows on screen while another page loads", async () => {
    mockCustomers(buildCustomers(100));
    const { user } = renderApp("/customers");
    await findRow("Customer 001");
    server.use(
      http.get("/api/v1/backoffice/customers", async () => {
        await delay(50);
      }),
    );

    await user.click(screen.getByRole("link", { name: "Page 5" }));

    await waitFor(() => {
      expect(screen.getByRole("table")).toHaveAttribute("aria-busy", "true");
    });
    expect(screen.getByText("Customer 001")).toBeInTheDocument();
    expect(await findRow("Customer 081")).toBeInTheDocument();
    expect(screen.getByRole("table")).toHaveAttribute("aria-busy", "false");
  });

  it("opens the last page when the requested one does not exist", async () => {
    mockCustomers(buildCustomers(45));
    const { router } = renderApp("/customers?page=99");

    expect(await findRow("Customer 045")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/customers?page=3");
  });

  it("offers a retry when loading fails", async () => {
    mockCustomers(buildCustomers(1));
    server.use(http.get("/api/v1/backoffice/customers", () => problem(400), { once: true }));
    const { user } = renderApp("/customers");

    await user.click(await screen.findByRole("button", { name: "Try again" }));

    expect(await findRow("Customer 001")).toBeInTheDocument();
  });
});

describe("sorting and filters", () => {
  beforeEach(() => {
    mockAuthServer(staff);
  });

  it("sorts by a column, reverses it on the second click and returns to page 1", async () => {
    const api = mockCustomers(buildCustomers(45));
    const { router, user } = renderApp("/customers?page=2");
    await findRow("Customer 021");

    await user.click(screen.getByRole("link", { name: "Email" }));
    await waitFor(() => {
      expect(router.state.location.href).toBe("/customers?sort=email");
    });
    expect(screen.getByRole("columnheader", { name: "Email" })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );

    await user.click(screen.getByRole("link", { name: "Email" }));
    await waitFor(() => {
      expect(router.state.location.href).toBe("/customers?sort=email&order=desc");
    });
    await waitFor(() => {
      expect(api.requests).toContainEqual(
        expect.objectContaining({ page: "1", sort: "email", order: "desc" }),
      );
    });
  });

  it("searches from page 1 and keeps the sorting", async () => {
    mockCustomers(buildCustomers(45));
    const { router, user } = renderApp("/customers?page=2&order=desc");

    await user.type(await screen.findByLabelText("Name or email"), " Customer 0 ");
    await user.selectOptions(screen.getByLabelText("Status"), "All");
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("1–20 of 45 customers")).toBeInTheDocument();
    expect(router.state.location.search).toEqual({
      order: "desc",
      status: "all",
      search: "Customer 0",
    });
  });

  it("reads a numeric search from the URL and ignores malformed values", async () => {
    const api = mockCustomers(buildCustomers(45));
    renderApp("/customers?search=12&page=-1&sort=password_hash&status=x");

    expect(await screen.findByText("1–1 of 1 customers")).toBeInTheDocument();
    expect(api.requests).toEqual([
      {
        page: "1",
        page_size: "20",
        sort: "full_name",
        order: "asc",
        status: "active",
        search: "12",
      },
    ]);
  });

  it("says so when nothing matches", async () => {
    mockCustomers([]);
    renderApp("/customers");

    expect(await screen.findByText("No customers found.")).toBeInTheDocument();
  });
});

describe("deactivation", () => {
  type User = ReturnType<typeof renderApp>["user"];

  async function openDialog(user: User, name: string) {
    await user.click(await screen.findByRole("button", { name: `Deactivate ${name}` }));
    return screen.findByRole("alertdialog", { name: `Deactivate ${name}?` });
  }

  beforeEach(() => {
    mockAuthServer(staff);
  });

  it("shows the customer who moved up from the next page", async () => {
    const api = mockCustomers(buildCustomers(45));
    const { user } = renderApp("/customers");
    await findRow("Customer 001");
    // The next page is already cached, with Customer 021 as its first row.
    await waitFor(() => {
      expect(requestedPages(api)).toEqual([1, 2]);
    });

    const dialog = await openDialog(user, "Customer 001");
    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));

    expect(await findRow("Customer 021")).toBeInTheDocument();
    expect(screen.queryByText("Customer 001")).not.toBeInTheDocument();
    expect(screen.getByText("1–20 of 44 customers")).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Next" }));

    // Not even for a moment may the outdated page from the cache appear.
    await waitFor(() => {
      expect(screen.getByRole("link", { name: "Page 2" })).toHaveAttribute("aria-current");
    });
    await waitFor(() => {
      expect(screen.getByRole("table")).toHaveAttribute("aria-busy", "false");
    });
    expect(screen.getAllByRole("row")[1]).toHaveTextContent("Customer 022");
  });

  it("drops cached pages of other filters too", async () => {
    mockCustomers(buildCustomers(45));
    const { queryClient, router, user } = renderApp("/customers?status=inactive");
    await screen.findByText("No customers found.");
    await router.navigate({ to: "/customers" });

    const dialog = await openDialog(user, "Customer 001");
    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));
    await findRow("Customer 021");

    const cached = queryClient.getQueryCache().findAll({ queryKey: ["backoffice", "customers"] });
    expect(cached.map((query) => query.queryKey[2])).not.toContainEqual(
      expect.objectContaining({ status: "inactive" }),
    );
  });

  it("returns to the previous page when the last one becomes empty", async () => {
    mockCustomers(buildCustomers(21));
    const { router, user } = renderApp("/customers?page=2");

    const dialog = await openDialog(user, "Customer 021");
    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));

    expect(await findRow("Customer 020")).toBeInTheDocument();
    expect(router.state.location.href).toBe("/customers");
  });

  it("changes nothing when cancelled", async () => {
    const api = mockCustomers(buildCustomers(1));
    const { user } = renderApp("/customers");

    const dialog = await openDialog(user, "Customer 001");
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(api.customers[0]?.is_active).toBe(true);
  });

  it("keeps the dialog open with a message when it fails", async () => {
    mockCustomers(buildCustomers(1));
    server.use(
      http.post("/api/v1/backoffice/customers/:id/deactivate", () => problem(500), { once: true }),
    );
    const { user } = renderApp("/customers");

    const dialog = await openDialog(user, "Customer 001");
    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("failed");

    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));
    expect(await screen.findByText("No customers found.")).toBeInTheDocument();
  });

  it("marks the customer as inactive when all of them are shown", async () => {
    mockCustomers(buildCustomers(1));
    const { user } = renderApp("/customers?status=all");

    const dialog = await openDialog(user, "Customer 001");
    await user.click(within(dialog).getByRole("button", { name: "Deactivate" }));

    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
    expect(await findRow("Customer 001")).toHaveTextContent("Inactive");
  });

  it("is not offered for inactive customers", async () => {
    mockCustomers(buildCustomers(1).map((customer) => ({ ...customer, is_active: false })));
    renderApp("/customers?status=inactive");

    expect(await findRow("Customer 001")).toHaveTextContent("Inactive");
    expect(screen.queryByRole("button", { name: /Deactivate/ })).not.toBeInTheDocument();
  });
});
