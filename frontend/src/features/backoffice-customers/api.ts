import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema.gen";
import { unwrap } from "@/shared/api/unwrap";

import type { CustomersSearch } from "./search";

export type Customer = components["schemas"]["CustomerRead"];

export const CUSTOMERS_KEY = ["backoffice", "customers"];

const PAGE_SIZE = 20;

export function customersQuery(search: CustomersSearch) {
  return queryOptions({
    queryKey: [...CUSTOMERS_KEY, search],
    queryFn: ({ signal }) =>
      unwrap(
        apiClient.GET("/api/v1/backoffice/customers", {
          params: { query: { ...search, page_size: PAGE_SIZE } },
          signal,
        }),
      ),
    // Keeps the current rows on screen until the next page arrives.
    placeholderData: keepPreviousData,
  });
}
