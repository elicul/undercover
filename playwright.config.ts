import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: "http://127.0.0.1:5181" },
  webServer: [
    {
      command: "uv run -m e2e.server",
      url: "http://127.0.0.1:8101/api/health",
    },
    {
      command: "npx vite dashboard --host 127.0.0.1 --port 5181 --strictPort",
      env: { CLAIMS_API: "http://127.0.0.1:8101" },
      url: "http://127.0.0.1:5181",
    },
  ],
});
