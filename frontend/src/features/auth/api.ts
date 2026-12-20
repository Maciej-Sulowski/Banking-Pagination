import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema.gen";
import { unwrap } from "@/shared/api/unwrap";

export type Credentials = components["schemas"]["LoginRequest"];

export function login(credentials: Credentials) {
  return unwrap(apiClient.POST("/api/v1/auth/login", { body: credentials }));
}
