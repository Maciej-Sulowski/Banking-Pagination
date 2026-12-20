import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/shared/api/errors";

const MAX_RETRIES = 2;

function shouldRetry(failureCount: number, error: Error) {
  // A 4xx response will not change on its own; network and server errors might.
  const isClientError = error instanceof ApiError && error.status < 500;
  return !isClientError && failureCount < MAX_RETRIES;
}

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // The default of 0 refetches on every mount, even for data loaded a moment ago.
        staleTime: 30_000,
        retry: shouldRetry,
      },
    },
  });
}
