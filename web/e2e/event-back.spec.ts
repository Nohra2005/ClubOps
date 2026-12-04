import { expect, test } from '@playwright/test';

// F-722: back from an event's Drafts goes to the event (and the task that opened it), not all events.
test('back from a draft section returns to the event and its task', async ({ page }) => {
  await page.goto('/events/ev-sunset-run');
  const back = page.locator('.back-link');
  await expect(back).toHaveText('All events');
  const row = page.locator('.task-row').last();
  const taskId = (await row.getAttribute('id'))!.replace(/^task-/, '');

  await page.goto(`/events/ev-sunset-run?tab=drafts&from=${encodeURIComponent(taskId)}`);
  await expect(back).toHaveText('Back to event');
  await back.click();
  await expect(page).toHaveURL(/\/events\/ev-sunset-run\?task=/);
  await expect(page.getByRole('button', { name: /^Tasks/ })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(page.locator(`[id="task-${taskId}"]`)).toBeInViewport();
  await expect(back).toHaveText('All events');

  await page.getByRole('button', { name: 'Drafts', exact: true }).click();
  await expect(back).toHaveText('Back to event');
  await back.click();
  await expect(page).toHaveURL(/\/events\/ev-sunset-run$/);
});
