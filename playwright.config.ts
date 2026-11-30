import { defineConfig } from '@playwright/test';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repoRoot = process.cwd();
const dataRoot = path.join(repoRoot, '.e2e-tmp', 'data');
const networkGuardPath = path.join(repoRoot, 'scripts', 'tests', 'setup-chan-mang-ngoai.mjs');
const networkGuardUrl = pathToFileURL(networkGuardPath).href;

// E2E runners do not need credentials, proxies, or inherited Node preloads.
for (const name of Object.keys(process.env)) {
  if (/(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH|PROXY|NODE_OPTIONS)/i.test(name)) {
    delete process.env[name];
  }
}
process.env.E2E_DATA_ROOT = dataRoot;

const serverEnv = {
  ...process.env,
  PORT: '4179',
  DASHBOARD_HOST: '127.0.0.1',
  NODE_OPTIONS: `--import "${networkGuardUrl}"`
};

export default defineConfig({
  globalTeardown: './tests/e2e/global-teardown.mjs',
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
    command: `"${process.execPath}" --import "${networkGuardUrl}" tests/e2e/serve-sandbox-server.mjs`,
    cwd: repoRoot,
    env: serverEnv,
    url: 'http://127.0.0.1:4179',
    reuseExistingServer: false,
    timeout: 30000
  }
});
