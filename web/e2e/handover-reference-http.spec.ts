import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { clubs, createWorkspace } from '../src/api/fixtures';

test('live role reference preserves approved sources and removes raw policy/contact gap actions', async ({
  page,
}) => {
  const w = createWorkspace('running-club');
  const writes: string[] = [];
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (route.request().method() !== 'GET') {
      writes.push(path);
      return route.fulfill({ status: 501, json: {} });
    }
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: w.members[0],
          role: 'president',
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path.startsWith('/api/handover-interviews/'))
      return route.fulfill({ body: 'null', contentType: 'application/json' });
    if (path === '/api/handover-overview')
      return route.fulfill({
        json: {
          as_of: '2026-12-03',
          roles: [
            {
              role: 'treasurer',
              name: 'Treasurer',
              events: [],
              tasks: [],
              approvals: [],
              knowledge: { count: 0, expiring: [] },
              needs_interview: true,
            },
          ],
        },
      });
    if (path.startsWith('/api/handover/'))
      return route.fulfill({
        json: {
          role: path.split('/').at(-1),
          sections: [
            {
              title: 'Club experience',
              entries: [
                {
                  text: 'Synthetic approved club lesson.',
                  source: { item_id: 'kh-example', label: 'Synthetic source' },
                },
              ],
            },
          ],
          gaps: [
            {
              topic: 'Synthetic raw policy gap',
              ask: 'An office',
              look_in: 'A document',
              question: 'This raw check is not an interview question.',
            },
          ],
        },
      });
    return route.fulfill({ json: [] });
  });
  await page.goto('/handover?role=treasurer');
  await expect(page.getByLabel('Guide for')).toHaveValue('treasurer');
  await expect(page.getByText('Synthetic approved club lesson.', { exact: true })).toBeVisible();
  await expect(page.getByText('Moving to the next officer', { exact: true })).toBeVisible();
  await expect(page.getByText('No open work is assigned to this role.')).toBeVisible();
  await expect(page.getByText('Questions for the outgoing cabinet', { exact: true })).toHaveCount(
    0,
  );
  await expect(page.getByText('Synthetic raw policy gap', { exact: true })).toHaveCount(0);
  await expect(
    page.getByRole('link', { name: 'Prepare an outgoing note', exact: true }),
  ).toHaveCount(0);
  await expect(page.getByText("I don't know this yet", { exact: false })).toHaveCount(0);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download text', exact: true }).click();
  const text = await readFile((await (await download).path())!, 'utf8');
  expect(text).toContain('Synthetic source');
  expect(text).not.toContain('raw policy gap');
  await page.goto('/handover/interview/president');
  await expect(page.getByText('This handover has not started.', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: /Send answers|Start handover/ })).toHaveCount(0);
  expect(writes).toEqual([]);
});
