import { test as base, expect } from '@playwright/test';

const loopbackHosts = new Set(['127.0.0.1', 'localhost', '::1', '[::1]']);

export const test = base.extend({
  page: async ({ page }, use) => {
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url());
      if (loopbackHosts.has(url.hostname)) return route.continue();
      return route.abort('blockedbyclient');
    });
    await use(page);
  }
});

export { expect };
