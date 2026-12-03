/** J-32: members' own tasks, club-only role choices and restoring dismissed tasks, in the demo workspace. */
import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { createWorkspace } from '../src/api/fixtures';

test('adds a task, offers only club roles, and restores a dismissed task as it was', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  event.status = 'approved';
  event.plan_outdated = false;
  await page.addInitScript((value) => {
    if (!localStorage.getItem('clubops.demo.workspace.v1.running-club'))
      localStorage.setItem('clubops.demo.workspace.v1.running-club', JSON.stringify(value));
  }, workspace);
  await page.goto('/events/ev-sunset-run');
  const form = page.getByRole('form', { name: 'Add a task' });
  await form.getByLabel('Task').fill('Collect the synthetic banner');
  await form.getByLabel('Due date').fill('2026-10-29');
  const role = form.getByLabel('Role');
  await expect(role.getByRole('option', { name: 'Social Media', exact: true })).toHaveCount(1);
  await expect(role.getByRole('option', { name: 'Adviser' })).toHaveCount(0);
  await expect(role.getByRole('option', { name: 'Communications' })).toHaveCount(0);
  await role.selectOption({ label: 'Treasurer' });
  await form.getByRole('button', { name: 'Add task', exact: true }).click();
  const owner = page.getByLabel('Role for Collect the synthetic banner');
  await expect(owner).toHaveValue('treasurer');
  await expect(page.getByText('Added by cabinet', { exact: true })).toBeVisible();
  await expect(form.getByLabel('Task')).toHaveValue('');

  const done = page.getByRole('checkbox', { name: 'Mark Collect the synthetic banner done' });
  await done.click(); // saved by the server before the box shows it
  await expect(done).toBeChecked();
  await page
    .getByRole('button', { name: 'Not needed for this event: Collect the synthetic banner' })
    .click();
  await page.getByRole('button', { name: '1 marked not needed' }).click();
  const removed = page.getByRole('region', { name: 'Marked not needed' });
  await expect(removed).toBeFocused();
  await expect(removed).toContainText('Treasurer · due 29 Oct · done');
  const axe = await new AxeBuilder({ page })
    .include('.add-task')
    .include('.dismissed-tasks')
    .analyze();
  expect(axe.violations).toEqual([]);
  await removed.getByRole('button', { name: 'Restore Collect the synthetic banner' }).click();
  await expect(owner).toHaveValue('treasurer');
  await expect(done).toBeChecked();

  await page.reload();
  await expect(owner).toHaveValue('treasurer');
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(
    0,
  );
});
