import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    // Must run before the React plugin, because it splits route files first.
    tanstackRouter({
      target: "react",
      autoCodeSplitting: true,
      routesDirectory: "./src/app/routes",
      generatedRouteTree: "./src/app/routeTree.gen.ts",
      quoteStyle: "double",
    }),
    react(),
    tailwindcss(),
  ],
  resolve: { tsconfigPaths: true },
  server: {
    // Serves the API from the same origin as the page, as a reverse proxy does in production.
    proxy: { "/api": "http://localhost:8000" },
  },
  test: {
    environment: "jsdom",
    // Not UTC, so that a mix-up between local time and UTC makes a test fail.
    env: { TZ: "Europe/Warsaw" },
    setupFiles: "./src/test/setup.ts",
    // Undoes vi.spyOn after each test, so a spy cannot leak into the next one.
    restoreMocks: true,
  },
});
