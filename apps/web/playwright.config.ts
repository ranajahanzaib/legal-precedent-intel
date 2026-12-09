import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://127.0.0.1:3006', ...devices['Desktop Chrome'] },
  webServer: { command: 'pnpm start --hostname 127.0.0.1 --port 3006', url: 'http://127.0.0.1:3006', reuseExistingServer: true, timeout: 120_000 },
  reporter: 'list',
});
