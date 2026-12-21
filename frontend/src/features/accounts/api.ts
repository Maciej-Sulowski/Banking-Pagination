import { queryOptions } from "@tanstack/react-query";

import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema.gen";
import { unwrap } from "@/shared/api/unwrap";

export type Account = components["schemas"]["AccountRead"];

export const accountsQuery = queryOptions({
  queryKey: ["accounts"],
  queryFn: ({ signal }) => unwrap(apiClient.GET("/api/v1/accounts", { signal })),
});
