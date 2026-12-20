import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/shared/api/client";
import { unwrap } from "@/shared/api/unwrap";

import { CUSTOMERS_KEY } from "./api";

export function useDeactivateCustomer() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (customerId: string) =>
      unwrap(
        apiClient.POST("/api/v1/backoffice/customers/{customer_id}/deactivate", {
          params: { path: { customer_id: customerId } },
        }),
      ),
    onSuccess: async () => {
      // The customers after this one move up by one row, so every cached page is now wrong:
      // the first row of the next page belongs to the current one. Pages that are not on
      // screen are dropped, because refreshing them later would first show the old rows.
      queryClient.removeQueries({ queryKey: CUSTOMERS_KEY, type: "inactive" });
      await queryClient.invalidateQueries({ queryKey: CUSTOMERS_KEY });
    },
  });
}
