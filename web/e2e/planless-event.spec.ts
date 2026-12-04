/** F-715: an event saved without a plan opens the form by itself and cannot be saved with the basics blank. Synthetic only. */
import { expect, test } from '@playwright/test';
import { fixture } from './c54-fixture';
import { eventFor } from '../src/api/fixtures';

test('an event saved without a plan opens the form, names what is missing, then offers the rebuild', async ({
  page,
}) => {
  await fixture(page, 'P714');
  const event = eventFor('ev-planless', 'Synthetic run', '2026-12-20', 'draft');
  event.task_count = 0;
  event.tasks_done = 0;
  event.fields.date = '';
  event.fields.venue = '';
  event.start = '';
  event.end = '';
  let saved: Record<string, string> | undefined;
  await page.route('**/api/events/ev-planless', async (route) => {
    if (route.request().method() === 'PATCH') {
      saved = route.request().postDataJSON().fields;
      event.fields = saved as typeof event.fields;
    }
    await route.fulfill({ json: event });
  });
  await page.goto('/events/ev-planless');
  await expect(page.getByText('Not planned yet.')).toBeVisible();
  const dialog = page.getByRole('dialog', { name: 'Fill in the event details' });
  await expect(dialog).toBeVisible();

  // The first Save says what is missing, in words and on the fields.
  await dialog.getByRole('button', { name: 'Save details', exact: true }).click();
  await expect(dialog.getByRole('alert').first()).toContainText('Fill in: Date, Place');
  await expect(dialog.getByLabel(/^Date/)).toHaveAttribute('aria-invalid', 'true');
  await expect(dialog.getByLabel(/^Place/)).toHaveAttribute('aria-invalid', 'true');
  expect(saved).toBeUndefined();

  await dialog.getByLabel(/^Date/).fill('2026-12-20');
  await dialog.getByLabel(/^Place/).fill('Green Field');
  await dialog.getByRole('button', { name: 'Save details', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Rebuild this plan?' })).toBeVisible();
  expect(saved?.venue).toBe('Green Field');
});

// F-716: leaving the planning page (to check Knowledge, say) keeps the plan and its open question.
test('planning stays in the background while you check Knowledge, and its question is still there', async ({
  page,
}) => {
  const { runId, state } = await fixture(page, 'P716');
  await page.goto('/events/new');
  await page
    .getByRole('textbox', { name: 'Describe your event' })
    .fill('Synthetic campus run next week');
  await page.getByRole('button', { name: /Plan it/ }).click();
  await expect(page.getByPlaceholder('Your answer')).toBeVisible();
  await page.goto('/knowledge');
  await expect(page).toHaveURL(/\/knowledge/);
  await page.goto('/events');
  await expect(page.getByText('A plan is in progress.')).toBeVisible();
  await page.getByRole('link', { name: 'Continue planning' }).click();
  await expect(page).toHaveURL(new RegExp(`run=${runId}`));
  await expect(page.getByPlaceholder('Your answer')).toBeVisible();
  // Opening "Plan an event" again also lands on the same plan, not a blank form.
  await page.goto('/events/new');
  await expect(page).toHaveURL(new RegExp(`run=${runId}`));
  expect(state.starts).toBe(1);
});
