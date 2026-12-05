import { expect, test } from '@playwright/test';

test('requires human detail confirmation and pauses for an agent question', async ({ page }) => {
  await page.goto('/events/new');
  await page
    .getByLabel('Describe your event')
    .fill('A friendly campus run with coffee next Thursday');
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
  await expect(page.getByRole('heading', { name: "Let's check the details." })).toBeVisible();
  await page.getByRole('spinbutton', { name: /Budget/ }).fill('0');
  await page.getByRole('checkbox', { name: /I checked the details/ }).check();
  const date = page.getByLabel(/^Date/);
  const originalDate = await date.inputValue();
  await date.fill('2026-10-21');
  await page.getByRole('button', { name: 'Confirm details', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('21 Oct was yesterday');
  await expect(page.getByPlaceholder('Your answer')).toHaveCount(0);
  await date.fill(originalDate);
  await page.getByRole('button', { name: 'Confirm details', exact: true }).click();
  await expect(page.getByPlaceholder('Your answer')).toBeVisible();
  await expect(page.locator('.agent-question')).toContainText('Will there be prizes?');
  const runs = await page.evaluate(() =>
    Object.keys(JSON.parse(localStorage.getItem('clubops.demo.workspace.v1.running-club')!).runs),
  );
  expect(runs).toHaveLength(1);
  await page.getByPlaceholder('Your answer').fill('No');
  await page.getByRole('button', { name: 'Answer and continue' }).click();
  await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeVisible();
  // F-645: a detail still open (sponsors) opens the box; the save rebuilds the plan, which then opens for an
  // ordinary Approve click: a rebuilt plan is never approved for the person (D-237).
  await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
  const box = page.getByRole('dialog', { name: 'Fill in every detail to approve' });
  await box.getByRole('button', { name: 'Save and approve', exact: true }).click();
  await expect(box.getByRole('combobox', { name: /sponsors/ })).toHaveJSProperty(
    'validity.valid',
    false,
  );
  await box.getByRole('combobox', { name: /sponsors/ }).selectOption('no');
  await box.getByRole('button', { name: 'Save and approve', exact: true }).click();
  await expect(
    page.getByText('Plan rebuilt with your details. Check it, then approve it.'),
  ).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText('Approved by Alex Morgan', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
  await expect(page.getByText('Approved by Alex Morgan', { exact: true })).toBeVisible();
  // C-73: the announcement fades away or closes; only a plain line in the event facts stays.
  await expect(page.locator('.approve-bar')).toHaveCount(0);
  await expect(page.locator('.toast')).toHaveCSS('animation-name', /toast-life|none/);
  await page.getByRole('button', { name: 'Dismiss notification' }).click();
  await expect(page.locator('.toast')).toHaveCount(0);
  await page.reload();
  await expect(page.locator('.event-facts')).toContainText('Approved by Alex Morgan');
  await expect(page.locator('.approve-bar')).toHaveCount(0);
});

test('a plan with no title says so and keeps Approve off (F-633)', async ({ page }) => {
  await page.goto('/events/new');
  await page.getByLabel('Describe your event').fill('A friendly campus run next Thursday');
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
  await page.getByRole('spinbutton', { name: /Budget/ }).fill('0');
  await page.getByRole('checkbox', { name: /I checked the details/ }).check();
  await page.getByRole('button', { name: 'Confirm details', exact: true }).click();
  await page.getByPlaceholder('Your answer').fill('No');
  await page.getByRole('button', { name: 'Answer and continue' }).click();
  await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeEnabled();
  // a live plan can finish without a title (the cabinet never gave one): clear it in the demo workspace
  await page.evaluate(() => {
    const key = 'clubops.demo.workspace.v1.running-club';
    const data = JSON.parse(localStorage.getItem(key)!);
    for (const e of data.events) e.fields.title = '';
    localStorage.setItem(key, JSON.stringify(data));
  });
  await page.reload();
  await expect(
    page.getByText('Add the event’s title before approving.', { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeDisabled();
});
