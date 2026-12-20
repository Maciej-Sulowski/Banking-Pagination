import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, vi } from "vitest";

import { server } from "./server";

// jsdom has no layout, so it does not implement scrolling, which the router calls on navigation.
vi.stubGlobal("scrollTo", vi.fn());

beforeAll(() => {
  // A request without a handler is a mistake in the test, not something to let through.
  server.listen({ onUnhandledFrame: "error" });
});

afterEach(() => {
  // Testing Library only cleans up on its own when Vitest globals are enabled.
  cleanup();
  server.resetHandlers();
});

afterAll(() => {
  server.close();
});
