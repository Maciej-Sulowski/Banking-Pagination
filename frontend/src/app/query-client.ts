import { QueryClient } from "@tanstack/react-query";

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // The default of 0 refetches on every mount, even for data loaded a moment ago.
        staleTime: 30_000,
      },
    },
  });
}
