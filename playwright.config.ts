import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 30000,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:4179',
    headless: true,
    viewport: { width: 1366, height: 900 }
  },
  webServer: {
    command: 'node scripts/dashboard-server.mjs',
    env: { PORT: '4179' },
    url: 'http://127.0.0.1:4179',
    reuseExistingServer: true,
    timeout: 15000
  }
});
