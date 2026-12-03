/** Synthetic club pixels, real cookies, actual upload endpoint and SQLite. No model calls. */
import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test.beforeEach(async ({ page, context }) => {
  expect(
    (
      await context.request.post('/api/auth/dev', {
        headers: { 'X-Requested-With': 'ClubOps' },
        data: { email: 'president@example.com' },
      })
    ).ok(),
  ).toBe(true);
  expect(
    (
      await context.request.delete('/api/club/logo', {
        headers: { 'X-Requested-With': 'ClubOps' },
      })
    ).ok(),
  ).toBe(true);
  await page.goto('/settings');
});

test('logo previews without writing, saves for another session, prints proportionally and removes cleanly', async ({
  page,
  context,
  browser,
}, testInfo) => {
  const card = page.getByRole('region', { name: 'Club identity', exact: true });
  await expect(card.getByRole('button', { name: 'Upload logo', exact: true })).toBeVisible();
  let writes = 0;
  page.on('request', (request) => {
    if (request.url().endsWith('/api/club/logo') && request.method() !== 'GET') writes++;
  });
  await card.getByLabel('Choose club logo').setInputFiles('e2e/fixtures/synthetic-club-logo.png');
  await expect(card.getByAltText('Selected club logo')).toBeVisible();
  expect(writes).toBe(0);
  await card.getByRole('button', { name: 'Cancel', exact: true }).click();
  expect((await (await context.request.get('/api/club/logo')).json()).logo).toBeNull();
  await card.getByLabel('Choose club logo').setInputFiles('e2e/fixtures/synthetic-club-logo.png');
  await card.getByRole('button', { name: 'Save logo', exact: true }).click();
  await expect(card.getByRole('button', { name: 'Replace logo' })).toBeVisible();
  expect(writes).toBe(1);
  const mark = page.locator('.club-selector .club-mark img');
  await expect(mark).toBeVisible();
  expect(
    await mark.evaluate((img: HTMLImageElement) => ({
      width: img.naturalWidth,
      height: img.naturalHeight,
      fit: getComputedStyle(img).objectFit,
    })),
  ).toEqual({ width: 240, height: 80, fit: 'contain' });
  await page.reload();
  await expect(page.locator('.club-selector .club-mark img')).toBeVisible();
  const second = await browser.newContext({ baseURL: 'http://127.0.0.1:5175' });
  try {
    await second.request.post('/api/auth/dev', {
      headers: { 'X-Requested-With': 'ClubOps' },
      data: { email: 'president@example.com' },
    });
    const otherPage = await second.newPage();
    await otherPage.goto('/settings');
    await expect(otherPage.locator('.club-selector .club-mark img')).toBeVisible();
  } finally {
    await second.close();
  }
  const accessibility = await new AxeBuilder({ page }).include('#identity').analyze();
  expect(accessibility.violations).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await card.screenshot({ path: testInfo.outputPath('club-identity.png') });
  await page.goto('/handover?role=president');
  await expect(page.getByRole('button', { name: 'Print / save PDF' })).toBeEnabled();
  await page.emulateMedia({ media: 'print' });
  await expect(page.locator('.club-print-heading img')).toBeVisible();
  await expect(page.locator('.bottom-dock')).toBeHidden();
  await page.emulateMedia({ media: 'screen' });
  await page.goto('/settings');
  await card.getByRole('button', { name: 'Remove logo', exact: true }).first().click();
  await page.getByRole('button', { name: 'Keep logo', exact: true }).click();
  await expect(card.getByRole('button', { name: 'Replace logo' })).toBeVisible();
  await card.getByRole('button', { name: 'Remove logo', exact: true }).first().click();
  await page.getByRole('dialog').getByRole('button', { name: 'Remove logo', exact: true }).click();
  await expect(card.getByRole('button', { name: 'Upload logo', exact: true })).toBeVisible();
  await expect(page.locator('.club-selector .club-mark img')).toHaveCount(0);
  await page.reload();
  await expect(card.getByRole('button', { name: 'Upload logo', exact: true })).toBeVisible();
});

test('failed save retains the selected file, never claims success and retries only on a click', async ({
  page,
  context,
}) => {
  const card = page.getByRole('region', { name: 'Club identity', exact: true });
  await card.getByLabel('Choose club logo').setInputFiles('e2e/fixtures/synthetic-club-logo.png');
  let attempts = 0;
  await page.route('**/api/club/logo', (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    attempts++;
    if (attempts === 1)
      return route.fulfill({
        status: 503,
        json: { detail: 'The image could not be saved. Please try again.' },
      });
    return route.continue();
  });
  await card.getByRole('button', { name: 'Save logo', exact: true }).click();
  await expect(card.getByRole('alert')).toContainText('could not be saved');
  await expect(card.getByAltText('Selected club logo')).toBeVisible();
  expect(attempts).toBe(1);
  expect((await (await context.request.get('/api/club/logo')).json()).logo).toBeNull();
  await card.getByRole('button', { name: 'Save logo', exact: true }).click();
  await expect(card.getByRole('button', { name: 'Replace logo' })).toBeVisible();
  expect(attempts).toBe(2);
  await page.route('**/api/club/logo/*', (route) => route.fulfill({ status: 404 }));
  await page.reload();
  await expect(page.locator('.club-selector .club-mark')).toContainText('RC');
});
