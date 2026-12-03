/** Real local API and SQLite, synthetic files, no provider calls. */
import { expect, test } from '@playwright/test';

const png = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGxkAAAAASUVORK5CYII=',
  'base64',
);

test('retains an unreadable original and persists a selected logo', async ({
  page,
  context,
}, testInfo) => {
  const signed = await context.request.post('/api/auth/dev', {
    headers: { 'X-Requested-With': 'ClubOps' },
    data: { email: `documents-${testInfo.project.name}@example.com` },
  });
  expect(signed.ok()).toBe(true);
  await page.goto('/settings');
  const interrupted = page.locator('.document-row').filter({ hasText: 'synthetic-retry.txt' });
  await interrupted.getByRole('button', { name: 'Retry reading' }).click();
  await expect(interrupted.getByRole('button', { name: 'Retry reading' })).toHaveCount(0);
  await expect(interrupted).toContainText('No facts found in this file.');
  await page.getByLabel('Upload source document').setInputFiles({
    name: 'synthetic-broken.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('Synthetic unreadable PDF'),
  });
  await expect(
    page.getByRole('alert').filter({ hasText: 'Original saved in Documents' }).first(),
  ).toBeVisible();
  const pdf = page.locator('.document-row').filter({ hasText: 'synthetic-broken.pdf' });
  await expect(pdf.getByRole('link', { name: 'Download original' })).toBeVisible();
  const href = await pdf.getByRole('link', { name: 'Download original' }).getAttribute('href');
  const original = await context.request.get(href!);
  expect((await original.body()).toString()).toBe('Synthetic unreadable PDF');
  await expect(pdf.getByRole('button', { name: 'Retry reading' })).toHaveCount(0);
  await expect(pdf.getByText(/Original saved/)).toBeVisible();
  expect(await pdf.count()).toBe(1);

  await page.getByLabel('Upload source document').setInputFiles({
    name: 'synthetic-logo.png',
    mimeType: 'image/png',
    buffer: png,
  });
  const image = page.locator('.document-row').filter({ hasText: 'synthetic-logo.png' });
  await image.getByRole('button', { name: 'Use as club logo' }).click();
  await expect(page.getByRole('img', { name: 'Club logo', exact: true })).toBeVisible();
  await page.reload();
  const logo = page.getByRole('img', { name: 'Club logo', exact: true });
  await expect(logo).toBeVisible();
  await expect.poll(() => logo.evaluate((node: HTMLImageElement) => node.naturalWidth)).toBe(1);
  const logoDownload = await page.getByRole('link', { name: 'Download logo' }).getAttribute('href');
  expect(await (await context.request.get(logoDownload!)).body()).toEqual(png);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath('originals-and-logo.png'), fullPage: true });
});
