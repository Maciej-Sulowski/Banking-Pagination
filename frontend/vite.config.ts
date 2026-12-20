import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { tsconfigPaths: true },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    // Undoes vi.spyOn after each test, so a spy cannot leak into the next one.
    restoreMocks: true,
  },
});
