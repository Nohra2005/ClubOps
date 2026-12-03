/** Real local API and SQLite, synthetic files, no provider calls. */
import { expect, test } from '@playwright/test';

const png = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGxkAAAAASUVORK5CYII=',
  'base64',
);

test('retains an unreadable original and makes a retained image the shared club logo', async ({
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
  // Settings lists documents; adding one happens in Chat (+), so the files arrive through the API here.
  const upload = (name: string, mimeType: string, buffer: Buffer) =>
    context.request.post('/api/documents', {
      headers: { 'X-Requested-With': 'ClubOps' },
      multipart: { file: { name, mimeType, buffer } },
    });
  const broken = await upload(
    'synthetic-broken.pdf',
    'application/pdf',
    Buffer.from('Synthetic unreadable PDF'),
  );
  expect(broken.status()).toBe(422);
  expect((await broken.json()).detail).toContain('Original saved in Documents');
  await page.reload();
  const pdf = page.locator('.document-row').filter({ hasText: 'synthetic-broken.pdf' });
  await expect(pdf.getByRole('link', { name: 'Download original' })).toBeVisible();
  const href = await pdf.getByRole('link', { name: 'Download original' }).getAttribute('href');
  const original = await context.request.get(href!);
  expect((await original.body()).toString()).toBe('Synthetic unreadable PDF');
  await expect(pdf.getByRole('button', { name: 'Retry reading' })).toHaveCount(0);
  await expect(pdf.getByText(/Original saved/)).toBeVisible();
  expect(await pdf.count()).toBe(1);

  expect((await upload('synthetic-logo.png', 'image/png', png)).ok()).toBe(true);
  await page.reload();
  const image = page.locator('.document-row').filter({ hasText: 'synthetic-logo.png' });
  await image.getByRole('button', { name: 'Use as club logo' }).click();
  await expect(page.getByText('Club logo saved for your club.')).toBeVisible();
  // The image becomes the one shared club logo (C-56), shown in Club identity after a reload.
  await page.reload();
  const card = page.getByRole('region', { name: 'Club identity', exact: true });
  await expect(card.getByRole('button', { name: 'Replace logo', exact: true })).toBeVisible();
  const identity = await (await context.request.get('/api/club/logo')).json();
  expect(identity.logo.width).toBe(1);
  expect((await context.request.get(identity.logo.url)).ok()).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath('originals-and-logo.png'), fullPage: true });
});
