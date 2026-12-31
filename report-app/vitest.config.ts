import { defineConfig } from "vitest/config"

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    // The tests import src/generated/, so it is written first: `vitest run` alone works in a fresh checkout.
    globalSetup: "./build.ts",
    // Off by default; metrics.yml turns it on. Every source file counts, imported by a test or not.
    coverage: { provider: "v8", include: ["src/**/*.ts"], exclude: ["src/generated/**"] }
  }
})
