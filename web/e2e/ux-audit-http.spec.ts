/** C-63: day-to-day UX regressions against synthetic HTTP responses. */
import { expect, test } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';

test('an officer finds their handover on Events and the live interview has no demo claim', async ({
  page,
}) => {
  const w = createWorkspace('running-club');
  const officer = { ...w.members[0], role: 'treasurer' as const };
  const interview = {
    id: 'synthetic-interview',
    club_id: clubs[0].id,
    term_id: 'synthetic-term',
    role: officer.role,
    outgoing: officer,
    round: 1,
    revision: 1,
    status: 'questions',
    preparation: 'full',
    questions: [
      {
        id: 'q1',
        text: 'Where are the synthetic records?',
        why: 'Help the next officer.',
        sources: [],
      },
    ],
    open_questions: [],
    answered_count: 0,
    skipped_count: 0,
    last_sent_count: 0,
    last_submission_id: null,
    received_submissions: [],
  };
  const writes: string[] = [];
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (route.request().method() !== 'GET') writes.push(path);
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: officer,
          role: officer.role,
          role_name: 'Treasurer',
          features: ['tasks', 'chat', 'upload'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path.startsWith('/api/handover-interviews/')) return route.fulfill({ json: interview });
    if (path === '/api/events') return route.fulfill({ json: w.events });
    return route.fulfill({ json: [] });
  });
  await page.goto('/events');
  await expect(page.getByRole('link', { name: 'Inbox', exact: true })).toHaveCount(0);
  await page.getByRole('link', { name: 'Answer your handover' }).click();
  await expect(
    page.getByRole('textbox', { name: 'Where are the synthetic records?' }),
  ).toBeVisible();
  await expect(page.getByText('Demo interview:', { exact: false })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Send answers', exact: true })).toBeVisible();
  expect(writes).toEqual([]);
});

test('teach mode has no ask chips and built-in rule scopes describe their behavior', async ({
  page,
}) => {
  const w = createWorkspace('running-club');
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: w.members[0],
          role: 'president',
          features: ['chat', 'upload'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path === '/api/knowledge')
      return route.fulfill({
        json: [
          {
            ...w.knowledge[0],
            item_id: 'synthetic-rule',
            title: 'Synthetic built-in rule',
            statement: 'Read its source.',
            tab: 'rules',
            status: 'current',
            applies_to: null,
            sources: [],
          },
        ],
      });
    return route.fulfill({ json: [] });
  });
  await page.goto('/chat');
  await expect(page.locator('.suggestions button').first()).toBeVisible();
  await page.getByRole('button', { name: 'Teach the club', exact: true }).click();
  await expect(page.locator('.suggestions')).toHaveCount(0);
  await page.goto('/knowledge');
  await expect(page.getByText('Checked against every event', { exact: false })).toBeVisible();
  await expect(page.getByText('Not picked yet: edit to pick')).toHaveCount(0);
});

test('hidden draft preference survives reload and unapproved tasks cannot be completed', async ({
  page,
}) => {
  const w = createWorkspace('running-club');
  const event = w.events.find((item) => item.tasks.length > 0)!;
  event.agent_run = undefined;
  event.status = 'planned';
  event.plan_outdated = false;
  event.hidden_drafts = [{ type: 'expense', why: 'Synthetic event has no expenses.' }];
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: w.members[0],
          role: 'president',
          features: ['tasks', 'drafts', 'plan_events'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path === `/api/events/${event.event_id}`) return route.fulfill({ json: event });
    if (path === '/api/cabinet') return route.fulfill({ json: w.members });
    return route.fulfill({ json: [] });
  });
  await page.goto(`/events/${event.event_id}`);
  await expect(page.getByRole('checkbox', { name: /Mark .* done/ }).first()).toBeDisabled();
  await page.goto(`/events/${event.event_id}?tab=drafts`);
  await page.locator('summary').filter({ hasText: 'Not needed for this event' }).click();
  const show = page.getByRole('button', { name: /Show the .*expense.* anyway/i });
  await show.click();
  await expect(show).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { name: /Expense/ })).toBeVisible();
  await expect(show).toHaveCount(0);
});

test('OSA answers copy individually, skip selection guidance and report clipboard failure', async ({
  page,
}) => {
  const w = createWorkspace('running-club');
  const event = w.events[0];
  event.agent_run = undefined;
  event.proposal = [
    {
      field_id: 'q09',
      label: 'Event title',
      value: 'Synthetic campus event',
      origin: 'stated',
      editable: true,
    },
    {
      field_id: 'q12',
      label: 'Which of the 17 SDGs does your event/activity contribute to?',
      value: '',
      origin: 'missing',
      note: 'Select the relevant SDGs on the OSA form.',
      editable: false,
    },
    {
      field_id: 'q30',
      label: 'Attachment',
      value: 'Attach the event file',
      origin: 'missing',
      file: true,
      editable: false,
    },
    { field_id: 'q18', label: 'Description', value: '', origin: 'missing', editable: true },
  ];
  const copied: string[] = [];
  await page.exposeFunction('recordCopy', (text: string) => copied.push(text));
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: {
        writeText: (text: string) =>
          (window as unknown as { recordCopy: (text: string) => Promise<void> }).recordCopy(text),
      },
    });
  });
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: w.members[0],
          role: 'president',
          features: ['plan_events'],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path.endsWith('/proposal/q09')) {
      event.proposal[0].value = route.request().postDataJSON().value;
      return route.fulfill({ json: { ok: true } });
    }
    if (path === `/api/events/${event.event_id}`) return route.fulfill({ json: event });
    return route.fulfill({ json: [] });
  });
  await page.goto(`/events/${event.event_id}?tab=proposal`);
  await page.getByRole('button', { name: 'Proposal', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Copy all', exact: true })).toHaveCount(0);
  await expect(page.locator('.proposal-row').nth(1)).toContainText('Select the relevant SDGs');
  await expect(
    page.locator('.proposal-row').nth(1).getByRole('button', { name: /^Copy/ }),
  ).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^Copy / })).toHaveCount(1);
  const copy = page.getByRole('button', { name: 'Copy Event title', exact: true });
  await copy.click();
  await expect.poll(() => copied).toEqual(['Synthetic campus event']);
  await page.getByRole('button', { name: 'Edit Event title', exact: true }).click();
  await page
    .getByRole('textbox', { name: 'Answer to Event title' })
    .fill('Updated synthetic title');
  await page.getByRole('button', { name: 'Save answer', exact: true }).click();
  await expect(copy).toBeVisible();
  await copy.click();
  await expect.poll(() => copied).toEqual(['Synthetic campus event', 'Updated synthetic title']);
  await page.evaluate(() => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
  });
  await copy.click();
  await expect(
    page.getByText('Clipboard access is unavailable. Select the text to copy it.'),
  ).toBeVisible();
  expect(copied).toHaveLength(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
