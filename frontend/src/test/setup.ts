import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// Testing Library only cleans up on its own when Vitest globals are enabled.
afterEach(cleanup);

// jsdom has no layout, so it does not implement scrolling, which the router calls on navigation.
vi.stubGlobal("scrollTo", vi.fn());
