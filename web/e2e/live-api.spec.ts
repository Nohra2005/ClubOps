/** Real local API, cookies, SQLite and planner; synthetic people and scripted model, no interceptions. */
import { expect, test } from '@playwright/test';

test('plans through the real API, requires approval, and retains the approved revision', async ({
  page,
  context,
}) => {
  const signedIn = await context.request.post('/api/auth/dev', {
    headers: { 'X-Requested-With': 'ClubOps' },
    data: { email: 'president@example.com' },
  });
  expect(signedIn.ok()).toBe(true);
  await page.goto('/events/new');
  await page.getByLabel('Describe your event').fill('Synthetic campus fun run on Green Field');
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Campus fun run', exact: true })).toBeVisible();
  const approve = page.getByRole('button', { name: 'Approve plan', exact: true });
  await expect(approve).toBeVisible();
  // F-530: open rule questions block approval until answered (D-276); an answer is never asked again (F-547).
  const box = page.getByRole('region', { name: 'Before you approve' });
  await expect(box).toBeVisible();
  await expect(approve).toBeDisabled();
  await expect(box.getByRole('button', { name: 'Ask OSA', exact: true })).toHaveCount(0);
  for (const input of await box.getByRole('textbox').all()) await input.fill("Don't know, ask OSA");
  await box.getByRole('button', { name: /and update the plan$/ }).click();
  await expect(page.getByRole('heading', { name: 'Campus fun run', exact: true })).toBeVisible();
  await expect(box).toHaveCount(0);
  await expect(approve).toBeEnabled();
  const eventId = new URL(page.url()).pathname.split('/').at(-1)!;
  const before = await context.request.get('/api/calendar?month=2026-11');
  expect(
    (await before.json()).items.some((item: { event_id: string }) => item.event_id === eventId),
  ).toBe(false);
  await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
  await expect(page.getByText('Approved by Synthetic President', { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText('Approved by Synthetic President', { exact: true })).toBeVisible();
  const after = await context.request.get('/api/calendar?month=2026-11');
  expect(
    (await after.json()).items.some((item: { event_id: string }) => item.event_id === eventId),
  ).toBe(true);
  await page.goto('/handover');
  await expect(page.getByRole('heading', { name: 'Role reference', exact: true })).toBeVisible();
  await expect(page.getByText('Questions for the outgoing cabinet', { exact: true })).toBeVisible();
  const guideResponse = page.waitForResponse('**/api/handover/events');
  await page.getByRole('combobox', { name: /Guide for/ }).selectOption('events');
  expect((await guideResponse).ok()).toBe(true);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.goto('/settings');
  await expect(page.getByText('Planner steps', { exact: true })).toBeVisible();
  await expect(page.getByText('Cost per successful recorded plan', { exact: true })).toBeVisible();
  await page.locator('.user-menu > summary').click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  expect((await context.request.get('/api/me')).status()).toBe(401);
});
