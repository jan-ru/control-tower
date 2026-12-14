import { defineConfig } from "vitest/config"

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    // Off by default; metrics.yml turns it on. Every source file counts, imported by a test or not.
    coverage: { provider: "v8", include: ["src/**/*.ts"] }
  }
})
