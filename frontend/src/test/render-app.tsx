import { createMemoryHistory } from "@tanstack/react-router";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { onTestFinished } from "vitest";

import { App } from "@/app/App";
import { createApp } from "@/app/create-app";

/** Render the real application at the given URL, with its own session, cache and history. */
export function renderApp(url = "/") {
  const { queryClient, router, dispose } = createApp(
    createMemoryHistory({ initialEntries: [url] }),
  );
  onTestFinished(dispose);
  render(<App queryClient={queryClient} router={router} />);
  return { queryClient, router, user: userEvent.setup() };
}
