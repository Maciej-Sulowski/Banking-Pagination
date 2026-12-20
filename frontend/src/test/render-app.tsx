import { createMemoryHistory } from "@tanstack/react-router";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { App } from "@/app/App";
import { createQueryClient } from "@/app/query-client";
import { createAppRouter } from "@/app/router";

/** Render the real application at the given URL, with its own cache and history. */
export function renderApp(url = "/") {
  const queryClient = createQueryClient();
  const router = createAppRouter({ queryClient }, createMemoryHistory({ initialEntries: [url] }));
  render(<App queryClient={queryClient} router={router} />);
  return { queryClient, router, user: userEvent.setup() };
}
