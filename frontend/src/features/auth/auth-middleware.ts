import type { Middleware } from "openapi-fetch";

import { AUTH_PATH_PREFIX } from "./api";
import type { Session } from "./session";

function withToken(request: Request, token: string) {
  const authorized = new Request(request);
  authorized.headers.set("Authorization", `Bearer ${token}`);
  return authorized;
}

/** Add the access token to API requests, and renew it once when the API rejects it. */
export function createAuthMiddleware(session: Session): Middleware {
  return {
    async onRequest({ request, schemaPath, options }) {
      if (schemaPath.startsWith(AUTH_PATH_PREFIX)) {
        return undefined;
      }

      const token = await session.getAccessToken();
      if (token === undefined) {
        return undefined;
      }

      // A request body can be read only once, so the retry needs its own copy.
      const retry = request.clone();
      const response = await options.fetch(withToken(request, token));
      if (response.status !== 401) {
        return response;
      }

      const newToken = await session.replaceToken(token);
      return newToken === undefined ? response : options.fetch(withToken(retry, newToken));
    },
  };
}
