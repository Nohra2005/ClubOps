import { expect, test } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';

test('F-515: use a custom role grant without enabling unrelated actions', async ({ page }) => {
  const workspace = createWorkspace('running-club');
  const writes: string[] = [];
  const inboxReads: string[] = [];
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me') {
      return route.fulfill({
        json: {
          user: { ...workspace.members[0], role: 'treasurer' },
          role: 'treasurer',
          role_key: 'event-researcher',
          role_name: 'Event researcher',
          features: ['chat'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 1, reminders: 0 },
        },
      });
    }
    if (path.startsWith('/api/inbox')) inboxReads.push(path);
    if (route.request().method() !== 'GET') writes.push(path);
    if (path === '/api/chat/ask') {
      return route.fulfill({
        json: {
          kind: 'unknown',
          known: false,
          basis: 'none',
          text: 'No approved answer in the sample club.',
          citations: [],
          ask: { who: 'The club president' },
        },
      });
    }
    if (path === '/api/review') return route.fulfill({ json: workspace.review });
    return route.fulfill({ status: 404, json: { detail: 'Not in this fixture' } });
  });

  await page.goto('/chat');
  await page.getByRole('textbox', { name: 'Ask your club' }).fill('Who schedules the venue?');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(page.getByText('No approved answer in the sample club.')).toBeVisible();
  await page.goto('/review');
  const firstFact = workspace.review.find(
    (item) => item.type === 'fact' && item.status === 'pending',
  );
  if (!firstFact) throw new Error('The fixture needs a pending fact');
  await expect(page.getByText(firstFact.title, { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: /approve|reject/i })).toHaveCount(0);
  await page.goto('/inbox');
  await expect(page.getByRole('heading', { name: 'Inbox access is restricted' })).toBeVisible();
  expect(inboxReads).toEqual([]);
  expect(writes).toEqual(['/api/chat/ask']);
});
