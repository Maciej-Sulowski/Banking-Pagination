import { http, HttpResponse } from "msw";

import type { Customer } from "@/features/backoffice-customers/api";

import { problem } from "./auth-server";
import { server } from "./server";

export function buildCustomers(count: number): Customer[] {
  return Array.from({ length: count }, (_, index) => ({
    id: `customer-${String(index + 1)}`,
    full_name: `Customer ${String(index + 1).padStart(3, "0")}`,
    email: `customer${String(index + 1)}@example.com`,
    is_active: true,
    created_at: "2026-05-01T22:30:00Z",
  }));
}

/** Serve customers like the real API: only those with the requested status, in pages. */
export function mockCustomers(initial: Customer[]) {
  const state = {
    customers: initial,
    /** Query strings of the list requests. */
    requests: [] as Record<string, string>[],
  };

  server.use(
    http.get("/api/v1/backoffice/customers", ({ request }) => {
      const params = Object.fromEntries(new URL(request.url).searchParams);
      state.requests.push(params);
      const page = Number(params.page);
      const pageSize = Number(params.page_size);
      const matching = state.customers.filter(
        ({ is_active, full_name }) =>
          (params.status === "all" || is_active === (params.status === "active")) &&
          full_name.includes(params.search ?? ""),
      );
      return HttpResponse.json({
        items: matching.slice((page - 1) * pageSize, page * pageSize),
        total: matching.length,
        page,
        page_size: pageSize,
      });
    }),
    http.post("/api/v1/backoffice/customers/:id/deactivate", ({ params }) => {
      state.customers = state.customers.map((customer) =>
        customer.id === params.id ? { ...customer, is_active: false } : customer,
      );
      const changed = state.customers.find(({ id }) => id === params.id);
      return changed ? HttpResponse.json(changed) : problem(404, "urn:problem:not-found");
    }),
  );
  return state;
}
