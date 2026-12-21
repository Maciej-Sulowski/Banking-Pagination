import { createFileRoute, notFound, stripSearchParams } from "@tanstack/react-router";

import { customersQuery } from "@/features/backoffice-customers/api";
import { CustomersPage } from "@/features/backoffice-customers/CustomersPage";
import {
  CUSTOMERS_SEARCH_DEFAULTS,
  customersSearchSchema,
} from "@/features/backoffice-customers/search";

export const Route = createFileRoute("/_authenticated/customers")({
  validateSearch: customersSearchSchema,
  search: { middlewares: [stripSearchParams(CUSTOMERS_SEARCH_DEFAULTS)] },
  beforeLoad: ({ context: { user } }) => {
    if (user.role !== "staff") {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- the router's own API
      throw notFound();
    }
  },
  loaderDeps: ({ search }) => search,
  loader: ({ context: { queryClient }, deps: search }) => {
    // Starts loading when a link is hovered. Not awaited: the page keeps showing the current
    // rows in the meantime, and reports errors itself.
    queryClient.query(customersQuery(search)).catch(() => null);
  },
  component: CustomersRoute,
});

function CustomersRoute() {
  return <CustomersPage search={Route.useSearch()} />;
}
