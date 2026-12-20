import createClient from "openapi-fetch";

import type { paths } from "./schema.gen";

/** API client whose paths, parameters and responses are typed from the backend's OpenAPI schema. */
export const apiClient = createClient<paths>({
  // The API is always on the page's own origin: Vite proxies it in development.
  // That keeps the SameSite=Strict refresh cookie working and needs no CORS.
  baseUrl: window.location.origin,
  // Looked up on every call, so tests can replace the global function.
  fetch: (request) => globalThis.fetch(request),
});
