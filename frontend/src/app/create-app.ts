import type { RouterHistory } from "@tanstack/react-router";

import { createAuthMiddleware } from "@/features/auth/auth-middleware";
import { createSession } from "@/features/auth/session";
import { apiClient } from "@/shared/api/client";

import { createQueryClient } from "./query-client";
import { createAppRouter } from "./router";

/** Create the parts of the application that live outside React, and connect them. */
export function createApp(history?: RouterHistory) {
  const queryClient = createQueryClient();
  const session = createSession();
  const router = createAppRouter({ queryClient, session }, history);
  const authMiddleware = createAuthMiddleware(session);
  apiClient.use(authMiddleware);

  session.subscribe((change) => {
    // The next user of this browser must never see the previous user's data.
    queryClient.clear();
    // Signing out leads to a clean login page. Otherwise the current page is checked again,
    // and the login page remembers where to return.
    void (change === "signed-out" ? router.navigate({ to: "/login" }) : router.invalidate());
  });

  return {
    queryClient,
    router,
    dispose: () => {
      apiClient.eject(authMiddleware);
      session.close();
      queryClient.clear();
    },
  };
}
