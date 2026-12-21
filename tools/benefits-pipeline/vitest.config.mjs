import { defineConfig } from "vitest/config";

export default defineConfig({
  test: { globalSetup: ["tests/build-once.ts"] },
});
