import { queryOptions } from "@tanstack/react-query";

import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema.gen";
import { unwrap } from "@/shared/api/unwrap";

export type Credentials = components["schemas"]["LoginRequest"];
export type CurrentUser = components["schemas"]["UserRead"];

/** Paths that establish the session themselves, so they are called without an access token. */
export const AUTH_PATH_PREFIX = "/api/v1/auth/";

// These calls run one at a time, so one that hangs would block all the others.
const timeout = () => AbortSignal.timeout(15_000);

export function login(credentials: Credentials) {
  return unwrap(apiClient.POST("/api/v1/auth/login", { body: credentials, signal: timeout() }));
}

export function refresh() {
  return unwrap(apiClient.POST("/api/v1/auth/refresh", { signal: timeout() }));
}

export function logout() {
  return unwrap(apiClient.POST("/api/v1/auth/logout", { signal: timeout() }));
}

export const currentUserQuery = queryOptions({
  queryKey: ["users", "me"],
  queryFn: ({ signal }) => unwrap(apiClient.GET("/api/v1/users/me", { signal })),
  // Read before every protected page, but changes rarely.
  staleTime: 5 * 60_000,
});
