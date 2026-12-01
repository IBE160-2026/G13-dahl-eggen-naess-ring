import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    projects: [
      {
        extends: true,
        test: {
          name: "unit",
          environment: "jsdom",
          include: ["src/**/*.test.{ts,tsx}", "scripts/**/*.test.mjs", "next.config.test.ts"],
          setupFiles: ["./src/shared/test/setup.ts"],
        },
      },
      {
        // npm run lint:selftest: plants violations in a copy of src/ (slow, own CI step).
        extends: true,
        test: {
          name: "lint-selftest",
          environment: "node",
          include: ["lint-selftest/**/*.test.mjs"],
          testTimeout: 180_000,
          hookTimeout: 180_000,
        },
      },
    ],
  },
});
