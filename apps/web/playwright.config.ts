import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://127.0.0.1:23010', ...devices['Desktop Chrome'] },
  webServer: { command: 'pnpm start --hostname 127.0.0.1 --port 23010', url: 'http://127.0.0.1:23010', reuseExistingServer: false, timeout: 120_000 },
  reporter: 'list',
});
