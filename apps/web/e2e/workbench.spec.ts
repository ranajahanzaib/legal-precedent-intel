import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';

mkdirSync(resolve(process.cwd(), '../../docs/screenshots'), { recursive: true });

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/audits', route => route.fulfill({
    status: route.request().method() === 'GET' ? 200 : 503,
    body: route.request().method() === 'GET' ? '[]' : '{}',
  }));
});

test('workbench renders without horizontal overflow at target viewports', async ({ page }) => {
  for (const [width, height] of [[1440, 1000], [1920, 1080], [768, 1024], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Authority review' })).toBeVisible();
    await expect(page.getByLabel('Citations or brief text')).toBeVisible();
    await expect(page.getByText('Not ingested')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: `../../docs/screenshots/workbench-${width}.png`, fullPage: true });
  }
});

test('theme toggle and citation audit controls respond', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Switch to light theme' }).click();
  await expect(page.locator('.shell')).toHaveClass(/theme-light/);
  await page.getByLabel('Citations or brief text').fill('556 U.S. 662');
  await expect(page.getByRole('button', { name: /Resolve citations/ })).toBeEnabled();
});

test('provider failure is presented as an error, without inventing a resolution', async ({ page }) => {
  await page.route('**/api/v1/audits', route => route.fulfill({ status: 503, body: '{}' }));
  await page.route('**/api/v1/citations/resolve', route => route.fulfill({ status: 503, body: '{}' }));
  await page.goto('/');
  await page.getByLabel('Citations or brief text').fill('556 U.S. 662');
  await page.getByRole('button', { name: /Resolve citations/ }).click();
  await expect(page.locator('.error-banner')).toContainText('API request failed (503)');
});
