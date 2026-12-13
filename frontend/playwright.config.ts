import { defineConfig } from "@playwright/test";
export default defineConfig({
  fullyParallel: true,
  workers: 3,
  testDir: "tests",
  timeout: 90000,
  use: {
    baseURL: process.env.TEST_URL || "http://127.0.0.1:3000",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
});
