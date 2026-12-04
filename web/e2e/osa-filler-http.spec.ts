import { expect, test } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';

test('OSA setup is honest before publication; copy works per answer without including labels', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events[0];
  event.agent_run = undefined;
  event.proposal = [
    {
      field_id: 'q09',
      label: 'Event title',
      value: 'Synthetic copy answer',
      origin: 'stated',
      editable: true,
    },
    {
      field_id: 'q12',
      label: 'SDGs',
      value: '',
      origin: 'missing',
      note: 'Select SDGs on the OSA form.',
      editable: false,
    },
    {
      field_id: 'q29',
      label: 'Poster',
      value: 'Attach your file',
      origin: 'missing',
      file: true,
      editable: false,
    },
  ];
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: workspace.members[0],
          role: 'president',
          features: ['plan_events'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path === `/api/events/${event.event_id}`) return route.fulfill({ json: event });
    return route.fulfill({ json: [] });
  });
  const copied: string[] = [];
  await page.exposeFunction('recordOsaCopy', (value: string) => copied.push(value));
  await page.addInitScript(() =>
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: {
        writeText: (value: string) =>
          (window as unknown as { recordOsaCopy: (value: string) => Promise<void> }).recordOsaCopy(
            value,
          ),
      },
    }),
  );
  await page.goto(`/events/${event.event_id}?tab=proposal`);
  const setup = page.getByRole('region', { name: 'Fill the OSA form', exact: true });
  await expect(setup).toContainText('Store installation is not available yet');
  await expect(setup.getByRole('button', { name: 'Check installation' })).toBeVisible();
  await setup.getByText('Set up the extension preview for testing', { exact: true }).click();
  await expect(setup.getByRole('link', { name: 'Download the extension preview' })).toHaveAttribute(
    'href',
    '/osa-extension-preview.zip',
  );
  await expect(page.getByRole('button', { name: 'Copy all', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^Copy / })).toHaveCount(1);
  await page.getByRole('button', { name: 'Copy Event title', exact: true }).click();
  await expect.poll(() => copied).toEqual(['Synthetic copy answer']);
  await page.evaluate(() =>
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined }),
  );
  await page.getByRole('button', { name: 'Copy Event title', exact: true }).click();
  await expect(
    page.getByText('Clipboard access is unavailable. Select the text to copy it.'),
  ).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
