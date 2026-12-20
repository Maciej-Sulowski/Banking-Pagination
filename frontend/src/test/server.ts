import { setupServer } from "msw/node";

/** Intercepts HTTP requests in tests. Each test registers the handlers it needs. */
export const server = setupServer();
