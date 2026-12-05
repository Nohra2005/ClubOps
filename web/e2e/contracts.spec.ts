/** These tests use the real HTTP adapter with intercepted synthetic responses, not a deployed API. */
import { expect, test, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { clubs, createWorkspace } from '../src/api/fixtures';
import { todayInBeirut } from '../src/lib';

test('HTTP C-35 only lists documented metadata and keeps unpublished writes unavailable', async ({
  page,
}) => {
  const unexpected: string[] = [];
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    if (path === '/api/me') return route.fallback();
    if (path === '/api/inbox/gmail' || path === '/api/calendar/connection')
      return route.fulfill({
        json: {
          state: 'not_set_up',
          source: null,
          can_connect: false,
          can_manage: false,
          access_changes_waiting: 0,
        },
      });
    if (path === '/api/inbox' || path === '/api/inbox/read' || path === '/api/inbox/skipped') {
      expect(route.request().method()).toBe('GET');
      return route.fulfill({ json: [] });
    }
    if (path === '/api/knowledge' || path === '/api/review' || path === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    unexpected.push(`${route.request().method()} ${path}`);
    return route.fulfill({ status: 501, json: { detail: 'Unpublished route' } });
  });
  await page.goto('/inbox');
  await expect(page.getByText('No email here yet.', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: /Read this|Confirm simulated read/ })).toHaveCount(
    0,
  );
  await page.goto('/setup');
  await expect(page.getByRole('region', { name: 'Forwarding setup' })).toContainText(
    'not available on this server yet',
  );
  await expect(page.getByLabel('Sample sending address')).toHaveCount(0);
  await page.goto('/review');
  await expect(page.getByRole('region', { name: 'Deadline lifecycle preview' })).toHaveCount(0);
  expect(unexpected).toEqual([]);
});

test.beforeEach(async ({ page }) => {
  await page.route('**/api/calendar/connection', (route) =>
    route.fulfill({
      json: { state: 'not_set_up', source: null, can_connect: false, access_changes_waiting: 0 },
    }),
  );
  await page.route('**/api/inbox/gmail', (route) =>
    route.fulfill({
      json: { state: 'not_set_up', source: null, can_connect: false, can_manage: false },
    }),
  );
  const workspace = createWorkspace('running-club');
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        user: workspace.members.find((member) => member.role === 'president'),
        role: 'president',
        club: clubs[0],
        counts: { overdue_events: 0, review: 0, reminders: 0 },
      },
    }),
  );
});

test('HTTP setup resumes durable progress and recovers a queue failure without resending an answer', async ({
  page,
}) => {
  await page.route('**/api/knowledge?**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  let position = 3;
  let answers = 0;
  await page.route('**/api/setup/next', async (route) => {
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    const body = route.request().postDataJSON();
    if (body.answer !== undefined) {
      answers++;
      expect(body).toEqual({ answer: 'Synthetic venue lesson.' });
      position = 4; // extraction was saved, but its queue completion response failed
      await route.fulfill({ status: 503, json: { detail: 'Synthetic internal error' } });
    } else
      await route.fulfill({
        json: {
          question: `Synthetic question ${position}`,
          index: position,
          total: 10,
          done: false,
          rules_count: 0,
        },
      });
  });
  await page.goto('/setup');
  await expect(
    page.getByText('No approved shared rules are available yet.', { exact: false }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await expect(page.locator('.setup-progress')).toContainText('3 of 10');
  await page.getByLabel('Your setup answer').fill('Synthetic venue lesson.');
  await page.getByRole('button', { name: 'Next question', exact: true }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByLabel('Your setup answer')).toHaveValue('Synthetic venue lesson.');
  await page.getByRole('button', { name: 'Resume saved setup' }).click();
  await expect(page.locator('.setup-progress')).toContainText('4 of 10');
  expect(answers).toBe(1);
  await page.getByRole('button', { name: /Stop for now/ }).click();
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await expect(page.locator('.setup-progress')).toContainText('4 of 10');
});

test('an incompatible setup response preserves the draft and allows an explicit retry', async ({
  page,
}) => {
  await page.route('**/api/knowledge?**', (route) => route.fulfill({ json: [] }));
  let invalid = true;
  await page.route('**/api/setup/next', async (route) => {
    const body = route.request().postDataJSON();
    const index = body.answer === undefined ? 1 : invalid ? 0 : 2;
    if (body.answer !== undefined) invalid = false;
    await route.fulfill({
      json: { question: 'Synthetic setup question', index, total: 10, done: false, rules_count: 0 },
    });
  });
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await page.getByLabel('Your setup answer').fill('Synthetic unsaved answer.');
  await page.getByRole('button', { name: 'Next question', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('incompatible data');
  await expect(page.getByLabel('Your setup answer')).toHaveValue('Synthetic unsaved answer.');
  await page.getByRole('button', { name: 'Next question', exact: true }).click();
  await expect(page.locator('.setup-progress')).toContainText('2 of 10');
  await expect(page.getByLabel('Your setup answer')).toHaveValue('');
});

test('an adviser cannot open the setup controls or post setup answers', async ({ page }) => {
  let changes = 0;
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        user: {
          member_id: 'm-adviser',
          name: 'Synthetic Adviser',
          email: 'adviser@example.com',
          role: 'adviser',
        },
        role: 'adviser',
        club: clubs[0],
        counts: { overdue_events: 0, review: 0, reminders: 0 },
      },
    }),
  );
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/knowledge?**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/setup/next', (route) => {
    changes++;
    return route.fulfill({ status: 403, json: {} });
  });
  await page.goto('/setup');
  await expect(page).toHaveURL(/\/events$/);
  await expect(page.getByRole('button', { name: 'Start or resume club setup' })).toHaveCount(0);
  expect(changes).toBe(0);
});

test('Google sign-in exchanges the credential without persisting it in browser storage', async ({
  page,
  context,
}) => {
  await page.addInitScript(() => {
    let accept: (value: { credential: string }) => void;
    window.google = {
      accounts: {
        id: {
          initialize(options) {
            accept = options.callback;
          },
          renderButton(element) {
            const button = document.createElement('button');
            button.textContent = 'Sign in with Google';
            button.onclick = () => {
              accept({ credential: 'synthetic-id-token' });
              accept({ credential: 'synthetic-id-token' });
            };
            element.append(button);
          },
          disableAutoSelect() {},
        },
      },
    };
  });
  let exchanges = 0;
  await page.route('**/api/auth/google', async (route) => {
    exchanges++;
    expect(route.request().postDataJSON()).toEqual({ credential: 'synthetic-id-token' });
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    await route.fulfill({
      json: { ok: true },
      headers: { 'Set-Cookie': 'clubops-test=synthetic-session; Path=/; HttpOnly; SameSite=Lax' },
    });
  });
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  await page.goto('/login');
  await page.getByRole('button', { name: 'Sign in with Google' }).click();
  await expect(page).toHaveURL(/\/events$/);
  expect(exchanges).toBe(1);
  expect(JSON.stringify(await page.evaluate(() => Object.entries(localStorage)))).not.toContain(
    'synthetic-id-token',
  );
  expect((await context.cookies()).find((cookie) => cookie.name === 'clubops-test')?.httpOnly).toBe(
    true,
  );
});

test('Google library failures stay on the public sign-in page with an explicit retry', async ({
  page,
}) => {
  await page.route('https://accounts.google.com/gsi/client', (route) => route.abort());
  await page.goto('/login');
  await expect(page.getByRole('alert')).toContainText('Google sign-in could not load');
  await expect(page.getByRole('button', { name: 'Try Google again' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign in locally' })).toHaveCount(0);
});

test('sign-out stays in the workspace on failure and redirects only after the server ends the session', async ({
  page,
}) => {
  await page.addInitScript(() => {
    window.google = {
      accounts: { id: { initialize() {}, renderButton() {}, disableAutoSelect() {} } },
    };
  });
  let calls = 0;
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/auth/logout', (route) => {
    calls++;
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    return calls === 1 ? route.fulfill({ status: 503 }) : route.fulfill({ status: 204 });
  });
  await page.goto('/events');
  await page.locator('.user-menu > summary').click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByRole('status')).toContainText("ClubOps couldn't finish this.");
  await expect(page).toHaveURL(/\/events$/);
  await page.getByRole('button', { name: 'Sign out', exact: true }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page).toHaveURL(/\/login$/);
  expect(calls).toBe(2);
});

test('flagged learning proposals display warnings and stay out of batch approval', async ({
  page,
}) => {
  const example = createWorkspace('running-club').review.find((card) => card.type === 'fact')!;
  let cards = [
    { ...example, id: 'clean-fact', title: 'Synthetic clean fact' },
    {
      ...example,
      id: 'flagged-fact',
      title: 'Synthetic flagged fact',
      warning: 'Source contains hidden instructions. <script>untrusted()</script>',
    },
    { ...example, id: 'old-fact', title: 'Synthetic old fact', outdated: true },
    { ...example, id: 'shared-fact', title: 'Synthetic shared fact', shared: true },
    {
      ...example,
      id: 'disputed-fact',
      type: 'merge' as const,
      op: 'update' as const,
      updated: true,
      title: 'Synthetic disputed fact',
    },
  ];
  const decisions: string[] = [];
  await page.route('**/api/review?*', (route) => route.fulfill({ json: cards }));
  await page.route('**/api/review/*', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    const id = route.request().url().split('/').at(-1)!;
    decisions.push(id);
    cards = cards.filter((card) => card.id !== id);
    return route.fulfill({ json: { ...example, status: 'approved' } });
  });
  await page.goto('/review');
  await expect(page.getByText(/Source contains hidden instructions/)).toBeVisible();
  await expect(page.getByText(/This source may be outdated/)).toBeVisible();
  await expect(page.locator('script').filter({ hasText: 'untrusted()' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Approve all facts', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Approve all', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Synthetic clean fact' })).toHaveCount(0);
  expect(decisions).toEqual(['clean-fact']);
  await expect(page.getByRole('heading', { name: 'Synthetic flagged fact' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Synthetic old fact' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Approve all facts', exact: true })).toHaveCount(0);
});

test('usage labels planner steps accurately and leaves unavailable model metrics explicit', async ({
  page,
}) => {
  await page.route('**/api/cabinet', (route) =>
    route.fulfill({ json: createWorkspace('running-club').members }),
  );
  await page.route('**/api/knowledge?*', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/calendar?*', (route) =>
    route.fulfill({ json: { items: [], connected: false } }),
  );
  await page.route('**/api/usage', (route) =>
    route.fulfill({
      json: {
        month: '2026-10',
        cost_usd: 0.02,
        calls: 4,
        calls_label: 'Planner steps',
        most_expensive_feature: 'Event planning',
        by_feature: [{ name: 'Event planning', calls: 4, cost_usd: 0.02 }],
        run_metrics: {
          recorded_runs: 1,
          successful_plans: 0,
          failed_runs: 1,
          cost_per_successful_plan: null,
        },
        trace_metrics: [],
        trace_metrics_available: false,
      },
    }),
  );
  await page.goto('/settings');
  await expect(page.getByText('Planner steps', { exact: true })).toBeVisible();
  await expect(page.getByText('Not available', { exact: true })).toBeVisible();
  await expect(
    page.getByText('Token, latency and retry metrics have not been recorded yet.'),
  ).toBeVisible();
  await expect(page.getByText('1 failed runs', { exact: true })).toBeVisible();
});

test('HTTP planner polls running, shows the published question and handles at_limit', async ({
  page,
}) => {
  let polls = 0;
  let answered = false;
  let continued = false;
  let allowQuestion = false;
  const wireRun = {
    run_id: 'run-wire-example',
    club_id: 'running-club',
    event_id: null,
    steps_used: 1,
    step_limit: 8,
    cost_usd: '0.006',
    cost_limit_usd: '0.025',
  };
  await page.route('**/api/runs/run-wire-example', (route) => {
    polls++;
    const question = continued || (!answered && allowQuestion);
    return route.fulfill({
      json: {
        ...wireRun,
        status: question ? 'waiting_for_user' : answered ? 'at_limit' : 'running',
        steps: [
          {
            n: 1,
            tool: question ? 'ask-user' : 'search-memory',
            text: question
              ? continued
                ? 'Which venue should we use?'
                : 'Will there be prizes?'
              : 'Read the approved notes',
            state: question ? 'question' : 'done',
          },
        ],
      },
    });
  });
  await page.route('**/api/runs/run-wire-example/answer', async (route) => {
    expect(route.request().postDataJSON()).toEqual({ text: 'No prizes' });
    answered = true;
    await route.fulfill({
      json: {
        ...wireRun,
        status: 'at_limit',
        steps: [{ n: 1, tool: 'search-memory', text: 'Read the approved notes', state: 'done' }],
      },
    });
  });
  await page.route('**/api/runs/run-wire-example/continue', (route) => {
    expect(route.request().method()).toBe('POST');
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    continued = true;
    return route.fulfill({ json: { ...wireRun, status: 'running', steps: [] } });
  });
  await page.goto('/events/new?run=run-wire-example');
  await expect(page.getByRole('status').filter({ hasText: 'Working on your plan' })).toBeVisible();
  await expect(page.locator('.agent-steps')).toContainText('Read the approved notes');
  allowQuestion = true;
  await expect(page.getByPlaceholder('Your answer')).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Working on your plan' })).toHaveCount(0);
  await expect(page.locator('.agent-panel')).toContainText('Will there be prizes?');
  await expect(page.locator('.agent-panel')).toContainText('$0.025');
  await page.getByPlaceholder('Your answer').fill('No prizes');
  await page.getByRole('button', { name: 'Answer and continue' }).click();
  await expect(page.getByText('This run reached its limit.', { exact: true })).toBeVisible();
  expect(polls).toBeGreaterThanOrEqual(2);
  await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Continue planning', exact: true }).click();
  await expect(page.getByPlaceholder('Your answer')).toBeVisible();
  await expect(page.locator('.agent-question')).toContainText('Which venue should we use?');
});

test('planning accepts a long next question after an answer without resending', async ({
  page,
}) => {
  let answers = 0;
  const longQuestion = 'Please confirm the following synthetic event detail. '.repeat(6);
  const run = {
    run_id: 'run-long-question',
    club_id: 'running-club',
    event_id: null,
    status: 'waiting_for_user',
    steps_used: 1,
    step_limit: 60,
    cost_usd: '0.001',
    cost_limit_usd: '0.05',
  };
  await page.route('**/api/runs/run-long-question', (route) =>
    route.fulfill({
      json: {
        ...run,
        steps: [
          {
            n: 1,
            tool: 'ask-user',
            state: 'question',
            text: answers ? longQuestion : 'What time?',
          },
        ],
      },
    }),
  );
  await page.route('**/api/runs/run-long-question/answer', (route) => {
    answers++;
    return route.fulfill({
      json: { ...run, steps: [{ n: 1, tool: 'ask-user', state: 'question', text: longQuestion }] },
    });
  });
  await page.goto('/events/new?run=run-long-question');
  await page.getByPlaceholder('Your answer').fill('At noon');
  await page.getByRole('button', { name: 'Answer and continue' }).click();
  await expect(page.locator('.agent-question')).toContainText(longQuestion);
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(answers).toBe(1);
});

test('HTTP stop leaves a limited run paused without sending an unsupported action', async ({
  page,
}) => {
  let writes = 0;
  page.on('request', (request) => {
    if (request.url().includes('/api/') && request.method() !== 'GET') writes++;
  });
  await page.route('**/api/runs/run-paused-example', (route) =>
    route.fulfill({
      json: {
        run_id: 'run-paused-example',
        club_id: 'running-club',
        event_id: null,
        status: 'at_limit',
        steps: [],
        steps_used: 8,
        step_limit: 8,
        cost_usd: '0.05',
        cost_limit_usd: '0.05',
      },
    }),
  );
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  await page.goto('/events/new?run=run-paused-example');
  await page.getByRole('button', { name: 'Stop here', exact: true }).click();
  await expect(page).toHaveURL(/\/events$/);
  expect(writes).toBe(0);
});

/** The chat sidebar lists events and saved conversations; these specs only exercise replies. */
async function stubChatLibrary(page: Page) {
  await page.route('**/api/events', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/chat/threads', (route) => route.fulfill({ json: [] }));
}

test('HTTP chat handles nullable uncertainty, citation IDs and HTTP-200 failures', async ({
  page,
}) => {
  let calls = 0;
  await page.route('**/api/chat/ask', (route) => {
    calls++;
    const json =
      calls === 1
        ? {
            status: 'ok',
            degraded: true,
            data: {
              known: false,
              text: 'Ask the example office about this specific case.',
              basis: 'none',
              citations: [],
              ask: { who: 'Example office', role: null },
              look_in: null,
            },
          }
        : calls === 2
          ? {
              known: true,
              text: 'These synthetic sources disagree.',
              basis: 'disputed',
              citations: ['kh-wire-example'],
            }
          : {
              status: 'failed',
              error: { code: 'upstream_error', message: 'PRIVATE UPSTREAM DIAGNOSTIC' },
              data: null,
            };
    return route.fulfill({ json });
  });
  await stubChatLibrary(page);
  await page.goto('/chat');
  await page.getByLabel('Ask your club', { exact: true }).fill('A synthetic first question');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(
    page.getByText('Ask the example office about this specific case.', { exact: true }),
  ).toBeVisible();
  await expect(page.locator('.reply-caption')).toHaveText('Who might know: Example office');
  await expect(page.locator('.not-sure')).toHaveCount(0);
  await expect(page.getByText(/Simple version: some checks were skipped/)).toBeVisible();
  await page.getByLabel('Ask your club', { exact: true }).fill('A synthetic second question');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(page.getByRole('link', { name: 'Review the disagreement' })).toHaveAttribute(
    'href',
    '/review',
  );
  await expect(page.locator('.source-chip')).toHaveAttribute('href', '/knowledge/kh-wire-example');
  await page.getByLabel('Ask your club', { exact: true }).fill('Keep this failed question');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(page.getByRole('alert')).toContainText("ClubOps couldn't finish this.");
  await expect(page.getByLabel('Ask your club', { exact: true })).toHaveValue(
    'Keep this failed question',
  );
  await expect(page.getByText('PRIVATE UPSTREAM DIAGNOSTIC')).toHaveCount(0);
});

test('HTTP calendar omits cancelled items and handles nullable times and member ownership', async ({
  page,
}) => {
  const open = {
    item_id: 'club/wire-example',
    club_id: 'running-club',
    event_id: null,
    kind: 'task',
    title: 'Synthetic open reminder',
    date: `${todayInBeirut().slice(0, 7)}-15`,
    start: null,
    end: null,
    owner_role: 'member',
    status: 'open',
    reminders: [{ before_days: null, on_day_at: '08:00:00', after_days: null }],
    repeat_until_done: false,
    link: null,
  };
  await page.route('**/api/calendar?*', (route) =>
    route.fulfill({
      json: {
        connected: false,
        items: [
          open,
          {
            ...open,
            item_id: 'ev-calendar-example/event',
            event_id: 'ev-calendar-example',
            kind: 'event',
            title: 'Synthetic club event',
            owner_role: 'all_cabinet',
          },
          {
            ...open,
            item_id: 'club/own-example',
            title: 'Synthetic president task',
            owner_role: 'president',
          },
          {
            ...open,
            item_id: 'club/cancelled-example',
            title: 'Synthetic cancelled reminder',
            status: 'cancelled',
          },
        ],
      },
    }),
  );
  await page.goto('/calendar');
  await expect(page.getByRole('button', { name: /^Synthetic club event/ })).toHaveClass(
    /calendar-event/,
  );
  await expect(page.getByRole('button', { name: /^Synthetic president task/ })).toHaveClass(
    /calendar-task/,
  );
  await expect(page.getByRole('button', { name: /^Synthetic open reminder/ })).toHaveCount(0);
  await page.getByRole('button', { name: 'All', exact: true }).click();
  await expect(page.getByRole('button', { name: /^Synthetic open reminder/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /^Synthetic cancelled reminder/ })).toHaveCount(0);
  await page.getByRole('button', { name: /^Synthetic open reminder/ }).click();
  await expect(page.getByRole('dialog')).toContainText('Member');
  await expect(page.getByRole('dialog')).toContainText('A club-wide reminder.');
});

test('event source returns to the event and any task marked not needed stays restorable', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  event.agent_run = undefined;
  const row = event.tasks.find((task) => task.requirement_id)!;
  event.warnings = [
    {
      warning_id: 'w-synthetic',
      name: 'Synthetic restriction',
      why: 'Check the date.',
      uncertain: false,
      source: row.source!,
    },
  ];
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.route('**/api/knowledge/**', (route) =>
    route.fulfill({ status: 404, json: { detail: 'missing' } }),
  );
  await page.route('**/api/tasks/**', async (route) => {
    // One list (D-304, F-607): dismissing a rule's task moves it to the restorable list.
    const { needed } = route.request().postDataJSON() as { needed?: boolean };
    const all = [...event.tasks, ...(event.dismissed_tasks ?? [])];
    if (needed === false) row.not_needed = true;
    if (needed === true) delete row.not_needed;
    event.tasks = all.filter((task) => !task.not_needed);
    event.dismissed_tasks = all.filter((task) => task.not_needed);
    return route.fulfill({ json: row });
  });
  await page.route('**/api/events/**', (route) => route.fulfill({ json: event }));
  await page.goto('/events/ev-sunset-run?tab=approvals');
  await expect(page.getByRole('button', { name: /^Approvals/ })).toHaveCount(0);
  await page.getByRole('region', { name: 'Event reminders' }).locator('.source-chip').click();
  await page.getByRole('link', { name: 'Back to event' }).click();
  await expect(page).toHaveURL(/\/events\/ev-sunset-run/);
  await page.getByRole('button', { name: `Not needed for this event: ${row.title}` }).click();
  const removed = page.getByRole('region', { name: 'Marked not needed' });
  await expect(removed).toContainText(row.title);
  await expect(page.getByRole('heading', { name: event.title })).toBeVisible();
  await removed.getByRole('button', { name: `Restore ${row.title}` }).click();
  await expect(
    page.getByRole('button', { name: `Not needed for this event: ${row.title}` }),
  ).toBeVisible();
  // F-652: a task with no rule behind it (a club habit, a standard step) can be marked not needed too
  const plain = event.tasks.find((task) => !task.requirement_id)!;
  await expect(
    page.getByRole('button', { name: `Not needed for this event: ${plain.title}` }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Proposal', exact: true }).click();
  await expect(
    page.getByText(
      'ClubOps never stores student IDs or phone numbers. Type it straight into the OSA form.',
    ),
  ).toHaveCount(2);
  await expect(page.getByText(/Attach files and submit on the form yourself/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Edit Requester.s AUB ID number/i })).toHaveCount(
    0,
  );
});

test('HTTP draft rejects a sent result and then accepts a matching published draft', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  event.drafts = {};
  event.agent_run = undefined;
  let calls = 0;
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.route('**/api/events/ev-sunset-run', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/ev-sunset-run/drafts/announcement', (route) => {
    calls++;
    const body = 'A synthetic announcement for human review.';
    if (calls > 1) event.drafts.announcement = { type: 'announcement', text: body, state: 'draft' };
    return route.fulfill({
      json: {
        event_id: event.event_id,
        draft_type: 'whatsapp_announcement',
        template_version: 'synthetic-1',
        body,
        based_on: [],
        subject: null,
        state: calls === 1 ? 'sent' : 'draft',
      },
    });
  });
  await page.goto('/events/ev-sunset-run?tab=drafts');
  const card = page
    .locator('.draft-card')
    .filter({ has: page.getByRole('heading', { name: 'WhatsApp announcement', exact: true }) });
  await card.getByRole('button', { name: 'Write draft', exact: true }).click();
  await expect(card.getByRole('alert')).toContainText('incompatible data');
  await expect(card.getByRole('textbox')).toHaveCount(0);
  await card.getByRole('button', { name: 'Write draft', exact: true }).click();
  await expect(card.getByRole('textbox')).toHaveValue('A synthetic announcement for human review.');
  await expect(card).toContainText('Draft · not sent');
});

test('event sections share the row evenly and follow keyboard and history navigation', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  await page.route('**/api/events/ev-sunset-run', (route) => route.fulfill({ json: event }));
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.goto('/events/ev-sunset-run?tab=approvals');
  const sections = page.getByRole('group', { name: 'Event sections' });
  const tasks = sections.getByRole('button', { name: /^Tasks/ });
  await expect(tasks).toHaveAttribute('aria-pressed', 'true');
  const widths = await sections
    .getByRole('button')
    .evaluateAll((buttons) => buttons.map((button) => button.getBoundingClientRect().width));
  expect(widths).toHaveLength(5);
  expect(Math.max(...widths) - Math.min(...widths)).toBeLessThan(1);
  const centerError = await tasks.evaluate((button) => {
    const text = document.createRange();
    text.selectNodeContents(button.firstChild!);
    const left = text.getBoundingClientRect().left;
    const right = button.querySelector('span')!.getBoundingClientRect().right;
    const bounds = button.getBoundingClientRect();
    return Math.abs((left + right) / 2 - (bounds.left + bounds.width / 2));
  });
  expect(centerError).toBeLessThan(1);
  await tasks.focus();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  const proposal = sections.getByRole('button', { name: 'Proposal' });
  await expect(proposal).toBeFocused();
  await expect(proposal).toHaveAttribute('aria-pressed', 'true');
  await expect(page).toHaveURL(/tab=proposal$/);
  await page.goBack();
  await expect(tasks).toHaveAttribute('aria-pressed', 'true');
});

test('the WhatsApp card toggles between the announcement and the reminder (F-711)', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  event.drafts = {};
  event.agent_run = undefined;
  const asked: string[] = [];
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.route('**/api/events/ev-sunset-run', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/ev-sunset-run/drafts/reminder', (route) => {
    asked.push('reminder');
    const body = 'A synthetic reminder for human review.';
    event.drafts.reminder = { type: 'reminder', text: body, state: 'draft' };
    return route.fulfill({
      json: {
        event_id: event.event_id,
        draft_type: 'reminder_message',
        template_version: 'synthetic-1',
        body,
        based_on: [],
        subject: null,
        state: 'draft',
      },
    });
  });
  await page.goto('/events/ev-sunset-run?tab=drafts');
  await expect(
    page.getByRole('heading', { name: 'WhatsApp announcement', exact: true }),
  ).toBeVisible();
  const toggle = page
    .locator('.draft-card')
    .getByRole('group', { name: 'WhatsApp message type' })
    .getByRole('button', { name: 'Reminder', exact: true });
  await toggle.click();
  // C-73: the switch sits inside the card and keeps focus when the card changes under it.
  await expect(toggle).toBeFocused();
  const card = page
    .locator('.draft-card')
    .filter({ has: page.getByRole('heading', { name: 'Reminder message', exact: true }) });
  await card.getByRole('button', { name: 'Write draft', exact: true }).click();
  await expect(card.getByRole('textbox')).toHaveValue('A synthetic reminder for human review.');
  expect(asked).toEqual(['reminder']);
  // C-73: every draft card is the same size when they sit side by side.
  if (page.viewportSize()!.width > 650) {
    const boxes = await page.locator('.draft-grid > .draft-card').evaluateAll((cards) =>
      cards.map((item) => {
        const box = item.getBoundingClientRect();
        return `${Math.round(box.width)}x${Math.round(box.height)}`;
      }),
    );
    expect(boxes.length).toBeGreaterThan(1);
    expect(new Set(boxes).size).toBe(1);
  }
});

test('draft tone is sent, kept for a rewrite, and a tone change alone can rewrite (F-639)', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const event = workspace.events.find((item) => item.event_id === 'ev-sunset-run')!;
  event.drafts = {};
  event.agent_run = undefined;
  const tones: unknown[] = [];
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.route('**/api/events/ev-sunset-run', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/ev-sunset-run/drafts/announcement', (route) => {
    const tone = route.request().postDataJSON().tone;
    tones.push(tone);
    const body = `A synthetic ${tone} announcement.`;
    event.drafts.announcement = { type: 'announcement', text: body, state: 'draft', tone };
    return route.fulfill({
      json: {
        event_id: event.event_id,
        draft_type: 'whatsapp_announcement',
        template_version: 'synthetic-1',
        body,
        based_on: [],
        subject: null,
        state: 'draft',
        tone,
      },
    });
  });
  await page.goto('/events/ev-sunset-run?tab=drafts');
  const card = page
    .locator('.draft-card')
    .filter({ has: page.getByRole('heading', { name: 'WhatsApp announcement', exact: true }) });
  await card.getByLabel('WhatsApp announcement tone').selectOption('formal');
  await card.getByRole('button', { name: 'Write draft', exact: true }).click();
  await expect(card.getByRole('textbox')).toHaveValue('A synthetic formal announcement.');
  await card.getByRole('button', { name: 'Rewrite' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel('WhatsApp announcement tone')).toHaveValue('formal');
  await expect(dialog.getByRole('button', { name: 'Rewrite', exact: true })).toBeDisabled();
  await dialog.getByLabel('WhatsApp announcement tone').selectOption('casual');
  await dialog.getByRole('button', { name: 'Rewrite', exact: true }).click();
  await expect(card.getByRole('textbox', { name: 'WhatsApp announcement draft' })).toHaveValue(
    'A synthetic casual announcement.',
  );
  expect(tones).toEqual(['formal', 'casual']);
});

test('starter checklist uploads require confirmation, reject failed acknowledgements and preserve retry files', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  await page.route('**/api/knowledge?*', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/cabinet', (route) => route.fulfill({ json: workspace.members }));
  await page.route('**/api/setup/next', (route) =>
    route.fulfill({
      json: { question: 'Synthetic done', index: 10, total: 10, done: true, rules_count: 27 },
    }),
  );
  let uploads = 0;
  await page.route('**/api/documents', (route) => {
    uploads++;
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    expect(route.request().postDataBuffer()?.toString()).toContain('Synthetic source');
    if (uploads === 1) return route.fulfill({ json: { detail: 'Not a document acknowledgement' } });
    if (uploads === 2) return route.fulfill({ status: 503, json: { detail: 'Synthetic failure' } });
    return route.fulfill({ json: { item_id: 'kh-synthetic-document', tab: 'documents' } });
  });
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  const checklist = page.getByRole('region', { name: "Your club's starter checklist" });
  await expect(checklist).toContainText('0 of 4');
  const file = checklist.getByLabel('Club rules or constitution file');
  await file.setInputFiles({
    name: 'synthetic-rules.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Synthetic source'),
  });
  expect(uploads).toBe(0);
  const send = checklist.getByRole('button', { name: 'Upload club rules for Review' });
  await send.evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(checklist.getByRole('alert')).toContainText('server did not confirm');
  await expect(file).toHaveValue(/synthetic-rules.txt$/);
  await expect(checklist).toContainText('0 of 4');
  await send.click();
  await expect(checklist.getByRole('alert')).toBeVisible();
  await expect(checklist).toContainText('0 of 4');
  await send.click();
  await expect(checklist).toContainText('1 of 4');
  expect(uploads).toBe(3);
  await expect(checklist).toContainText('contents still need Review');
  await page.reload();
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await expect(checklist).toContainText('1 of 4');
  expect(uploads).toBe(3);
  const ticks = await page.evaluate(() =>
    Object.entries(localStorage)
      .filter(([key]) => key.startsWith('clubops.starter.v1.'))
      .map(([, value]) => value),
  );
  expect(ticks.join('')).not.toContain('synthetic-rules');
  expect(ticks.join('')).not.toContain('Synthetic source');
});

test('starter cabinet action uses the existing API and local checks do not call learning', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  let members = workspace.members;
  let added = 0;
  let learned = 0;
  await page.route('**/api/knowledge?*', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/calendar?*', (route) =>
    route.fulfill({ json: { connected: false, items: [] } }),
  );
  await page.route('**/api/usage', (route) => route.fulfill({ json: workspace.usage }));
  await page.route('**/api/cabinet', (route) => {
    if (route.request().method() === 'POST') {
      added++;
      expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
      const member = { ...route.request().postDataJSON(), member_id: 'm-starter-example' };
      members = [...members, member];
      return route.fulfill({ json: member });
    }
    return route.fulfill({ json: members });
  });
  await page.route('**/api/setup/next', (route) =>
    route.fulfill({
      json: { question: 'Synthetic done', index: 10, total: 10, done: true, rules_count: 27 },
    }),
  );
  await page.route('**/api/chat/teach', (route) => {
    learned++;
    return route.fulfill({ status: 500 });
  });
  await page.route('**/api/documents', (route) => {
    learned++;
    return route.fulfill({ status: 500 });
  });
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await page.getByRole('link', { name: 'Add or check cabinet members' }).click();
  await expect(page).toHaveURL(/\/settings#cabinet$/);
  await page.getByRole('button', { name: 'Add member', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Name', { exact: true }).fill('Synthetic Starter Member');
  await dialog.getByLabel('Email', { exact: true }).fill('starter@example.com');
  await dialog.getByRole('button', { name: 'Add member', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(added).toBe(1);
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  await page.getByLabel('I have checked the cabinet list').check();
  await page
    .getByLabel('I have checked places and partners, including anything still unknown')
    .check();
  await expect(page.getByRole('region', { name: "Your club's starter checklist" })).toContainText(
    '2 of 4',
  );
  expect(learned).toBe(0);
});

test('starter cabinet confirmation waits for a valid server list', async ({ page }) => {
  const workspace = createWorkspace('running-club');
  let valid = false;
  await page.route('**/api/knowledge?*', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/cabinet', (route) =>
    route.fulfill({ json: valid ? workspace.members : { detail: 'Synthetic malformed list' } }),
  );
  await page.route('**/api/setup/next', (route) =>
    route.fulfill({
      json: { question: 'Synthetic done', index: 10, total: 10, done: true, rules_count: 27 },
    }),
  );
  await page.goto('/setup');
  await page.getByRole('button', { name: 'Start or resume club setup' }).click();
  const checklist = page.getByRole('region', { name: "Your club's starter checklist" });
  await expect(checklist.getByRole('alert')).toContainText('server did not return a cabinet list');
  await expect(checklist.getByLabel('I have checked the cabinet list')).toHaveCount(0);
  await expect(checklist).toContainText('0 of 4');
  valid = true;
  await checklist.getByRole('button', { name: 'Try again', exact: true }).click();
  await checklist.getByLabel('I have checked the cabinet list').check();
  await expect(checklist).toContainText('1 of 4');
});

test('shared review shows comparison quotes, puts updates first in one list and sends the president choice', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  const [fact, merge] = ['fact', 'merge'].map((type) =>
    workspace.review.find((card) => card.type === type && !card.updated)!,
  );
  const conflict = workspace.review.find((card) => card.updated)!;
  let cards = [
    { ...fact, id: 'private-example', shared: false, source: { ...fact.source, quote: undefined } },
    {
      ...merge,
      id: 'shared-merge',
      shared: true,
      source: { ...merge.source, quote: 'Synthetic proposed quote <script>untrusted()</script>' },
      alternative: {
        ...merge.alternative!,
        source: { ...merge.alternative!.source, quote: 'Synthetic existing quote' },
      },
    },
    { ...conflict, id: 'first-conflict', shared: false },
  ];
  const decisions: Record<string, unknown>[] = [];
  await page.route('**/api/review?*', (route) => route.fulfill({ json: cards }));
  await page.route('**/api/review/*', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    const payload = route.request().postDataJSON();
    expect(route.request().headers()['x-requested-with']).toBe('ClubOps');
    decisions.push(payload);
    const result = { ...cards[1], status: 'approved' };
    cards = cards.filter((card) => card.id !== 'shared-merge');
    return route.fulfill({ json: result });
  });
  await page.goto('/review');
  await expect(page.locator('.review-card').first()).toHaveAttribute('id', 'first-conflict');
  // F-589: one list, no Disagreements filter; the update is marked in red with the old fact beside the new one.
  await expect(page.getByRole('tab', { name: 'Disagreements' })).toHaveCount(0);
  await expect(page.locator('#first-conflict')).toHaveClass(/updated/);
  await expect(page.locator('#first-conflict')).toContainText('Needs review — updated');
  await expect(page.locator('#first-conflict')).toContainText('Old (in Knowledge now)');
  await expect(
    page.locator('#first-conflict').getByRole('button', { name: 'Approve update' }),
  ).toBeVisible();
  await expect(page.locator('#shared-merge')).not.toHaveClass(/updated/);
  const card = page.locator('#shared-merge');
  await expect(card.getByText('Shared with all AUB clubs', { exact: true })).toBeVisible();
  await expect(card.getByRole('blockquote')).toHaveCount(2);
  await expect(
    card.getByText('Synthetic proposed quote <script>untrusted()</script>', { exact: true }),
  ).toBeVisible();
  await expect(page.locator('script').filter({ hasText: 'untrusted()' })).toHaveCount(0);
  await expect(page.locator('#private-example')).toContainText('No source quote supplied.');
  await card.getByRole('switch').uncheck();
  expect(decisions).toEqual([]);
  await card.getByRole('button', { name: 'Merge', exact: true }).click();
  await expect(card).toHaveCount(0);
  expect(decisions[0]).toMatchObject({ decision: 'merge', shared: false });
});

test('a non-president cannot decide shared facts or change sharing and private decisions omit the override', async ({
  page,
}) => {
  const workspace = createWorkspace('running-club');
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        user: workspace.members[0],
        role: 'secretary',
        club: clubs[0],
        counts: { overdue_events: 0, review: 0, reminders: 0 },
      },
    }),
  );
  const example = workspace.review.find((card) => card.type === 'fact')!;
  let cards = [
    { ...example, id: 'shared-fact', shared: true },
    { ...example, id: 'private-fact', shared: false },
  ];
  const requests: Record<string, unknown>[] = [];
  await page.route('**/api/review?*', (route) => route.fulfill({ json: cards }));
  await page.route('**/api/review/*', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    requests.push(route.request().postDataJSON());
    cards = cards.filter((card) => card.id !== 'private-fact');
    return route.fulfill({ json: { ...example, status: 'approved' } });
  });
  await page.goto('/review');
  await expect(page.locator('#shared-fact').getByRole('button')).toHaveCount(0);
  await expect(page.getByRole('switch')).toHaveCount(0);
  await page.locator('#private-fact').getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(page.locator('#private-fact')).toHaveCount(0);
  expect(requests).toHaveLength(1);
  expect(requests[0]).not.toHaveProperty('shared');
});

test('a rejected sharing decision preserves edits and the choice until a deliberate retry', async ({
  page,
}) => {
  const example = createWorkspace('running-club').review.find((card) => card.type === 'fact')!;
  let pending = true;
  const requests: Record<string, unknown>[] = [];
  await page.route('**/api/review?*', (route) =>
    route.fulfill({ json: pending ? [{ ...example, id: 'retry-fact', shared: false }] : [] }),
  );
  await page.route('**/api/review/*', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    requests.push(route.request().postDataJSON());
    if (requests.length === 1)
      return route.fulfill({ status: 403, json: { detail: 'Synthetic server refusal' } });
    pending = false;
    return route.fulfill({ json: { ...example, status: 'approved', shared: true } });
  });
  await page.goto('/review');
  const card = page.locator('#retry-fact');
  await card.getByRole('switch').check();
  await expect(page.getByRole('button', { name: 'Approve all facts', exact: true })).toHaveCount(0);
  expect(requests).toHaveLength(0);
  await card.getByRole('button', { name: 'Edit then approve' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Proposed statement').fill('Synthetic edited fact.');
  await dialog.getByRole('button', { name: 'Confirm decision' }).click();
  await expect(dialog.getByRole('alert')).toBeVisible();
  await expect(dialog.getByLabel('Proposed statement')).toHaveValue('Synthetic edited fact.');
  await dialog.getByRole('button', { name: 'Confirm decision' }).click();
  await expect(card).toHaveCount(0);
  expect(requests).toHaveLength(2);
  expect(
    requests.every(
      (request) => request.shared === true && request.edited_text === 'Synthetic edited fact.',
    ),
  ).toBe(true);
});

test('HTTP inbox renders metadata and skip reasons without bodies, automatic writes or storage', async ({
  page,
}) => {
  const calls: string[] = [];
  const subject = '<img src=x onerror=untrusted()> Synthetic subject';
  await page.route('**/api/inbox**', (route) => {
    const path = new URL(route.request().url()).pathname;
    calls.push(`${route.request().method()} ${path}`);
    if (path === '/api/inbox/gmail')
      return route.fulfill({
        json: { state: 'not_set_up', source: null, can_connect: false, can_manage: false },
      });
    if (path === '/api/inbox/read') return route.fulfill({ json: [] });
    return route.fulfill({
      json:
        path === '/api/inbox'
          ? [
              {
                id: 'synthetic-waiting',
                subject,
                date: null,
                forwarded_by: null,
                body: 'PRIVATE_BODY_CANARY',
              },
            ]
          : [
              {
                id: 'synthetic-skipped',
                subject: 'Synthetic skipped forward',
                reason: 'not_osa',
                why: 'ClubOps only reads e-mails forwarded from OSA staff',
                body: 'PRIVATE_BODY_CANARY',
              },
            ],
    });
  });
  await page.goto('/inbox');
  await expect(page.getByText(subject, { exact: true })).toBeVisible();
  await expect(
    page.getByText('The original sender isn’t on the OSA staff list.', { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('main')).not.toContainText('not_osa');
  await expect(page.getByText(/Received: Not supplied/)).toBeVisible();
  await expect(page.getByRole('main')).not.toContainText('PRIVATE_BODY_CANARY');
  await expect(page.locator('img[src="x"]')).toHaveCount(0);
  await expect(
    page.getByRole('button', { name: 'Read this · costs money', exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirm paid read', exact: true })).toHaveCount(0);
  expect(
    calls.every((call) =>
      [
        'GET /api/inbox',
        'GET /api/inbox/read',
        'GET /api/inbox/skipped',
        'GET /api/inbox/gmail',
      ].includes(call),
    ),
  ).toBe(true);
  expect(
    await page.evaluate(() =>
      JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)]),
    ),
  ).not.toContain('PRIVATE_BODY_CANARY');
  expect(
    await page.evaluate(() =>
      JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)]),
    ),
  ).not.toContain('Synthetic subject');
  expect((await new AxeBuilder({ page }).include('main').analyze()).violations).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
});

test('HTTP inbox shows a failed list as an error, never as empty, and reloads only on a click', async ({
  page,
}) => {
  let waitingCalls = 0;
  let unavailable = true;
  const writes: string[] = [];
  await page.route('**/api/inbox**', (route) => {
    if (route.request().method() !== 'GET') writes.push(route.request().method());
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/inbox') {
      waitingCalls++;
      return unavailable
        ? route.fulfill({ status: 503, json: { detail: 'PRIVATE_ERROR_CANARY' } })
        : route.fulfill({ json: [] });
    }
    if (path === '/api/inbox/read') return route.fulfill({ json: [] });
    return route.fulfill({
      json: [
        {
          id: 'skip-one',
          subject: 'Synthetic skipped',
          reason: 'not_osa',
          why: 'Synthetic free-check refusal',
        },
      ],
    });
  });
  await page.goto('/inbox');
  const email = page.getByRole('region', { name: 'Email', exact: true });
  await expect(email.getByRole('alert')).toBeVisible();
  await expect(email).not.toContainText('No email here yet.');
  // React development checks can mount twice; every initial request must fail.
  expect(waitingCalls).toBeGreaterThan(0);
  const beforeRetry = waitingCalls;
  unavailable = false;
  await email.getByRole('button', { name: 'Try again', exact: true }).click();
  await expect(page.getByText('Synthetic skipped', { exact: true })).toBeVisible();
  await expect(email.getByRole('alert')).toHaveCount(0);
  await expect(page.getByRole('main')).not.toContainText('PRIVATE_ERROR_CANARY');
  expect(waitingCalls).toBe(beforeRetry + 1);
  expect(writes).toEqual([]);
});

test('HTTP inbox rejects an ambiguous response and shows server denial without false empty success', async ({
  page,
}) => {
  await page.route('**/api/inbox**', (route) =>
    new URL(route.request().url()).pathname === '/api/inbox'
      ? route.fulfill({
          json: [
            { id: 'same', subject: 'PRIVATE_PARTIAL_CANARY' },
            { id: 'same', subject: 'PRIVATE_PARTIAL_CANARY' },
          ],
        })
      : route.fulfill({ status: 403, json: { detail: 'PRIVATE_ERROR_CANARY' } }),
  );
  await page.goto('/inbox');
  await expect(page.getByRole('alert')).toHaveCount(2);
  await expect(page.getByRole('main')).not.toContainText('PRIVATE_');
  await expect(page.getByText('No email here yet.', { exact: true })).toHaveCount(0);
});

test('HTTP inbox makes unavailable candidate routes visible without demo fallback', async ({
  page,
}) => {
  await page.route('**/api/inbox**', (route) =>
    route.fulfill({ status: 501, json: { detail: 'Not installed' } }),
  );
  await page.goto('/inbox');
  await expect(page.getByRole('alert')).toHaveCount(2);
  await expect(page.getByRole('alert').first()).toContainText('not connected to the server yet');
  await expect(page.getByText('No email here yet.', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Demo read outcomes', { exact: true })).toHaveCount(0);
});

test('HTTP inbox does not request cabinet metadata in an adviser session', async ({ page }) => {
  const workspace = createWorkspace('running-club');
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        user: workspace.members[0],
        role: 'adviser',
        club: clubs[0],
        counts: { overdue_events: 0, review: 0, reminders: 0 },
      },
    }),
  );
  const calls: string[] = [];
  await page.route('**/api/inbox**', (route) => {
    calls.push(route.request().url());
    return route.fulfill({ status: 403, json: { detail: 'Not permitted' } });
  });
  await page.goto('/inbox');
  await expect(
    page.getByRole('heading', { name: 'Inbox is for cabinet members.', exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: /Refresh.*email/ })).toHaveCount(0);
  expect(calls).toEqual([]);
});

test('C-35 expiry drafts are excluded from batch approval and preserved on failure', async ({
  page,
}) => {
  const base = createWorkspace('running-club').review.find((card) => card.type === 'fact')!;
  const cards = [
    {
      ...base,
      id: 'expiry-change',
      title: 'Synthetic dated fact',
      statement: 'Synthetic standing instruction.',
      group: 'Expiry fixtures',
      shared: false,
      valid_to: '2099-12-31',
    },
    {
      ...base,
      id: 'expiry-clear',
      title: 'Synthetic clear date',
      statement: 'Synthetic standing instruction.',
      group: 'Expiry fixtures',
      shared: false,
      valid_to: '2099-12-31',
    },
    {
      ...base,
      id: 'expiry-hint',
      title: 'Synthetic dated text',
      statement: 'Synthetic deadline December 4.',
      group: 'Expiry fixtures',
      shared: false,
      valid_to: null,
    },
    {
      ...base,
      id: 'expiry-comparison',
      type: 'merge',
      title: 'Synthetic comparison',
      group: 'Expiry fixtures',
      valid_to: '2099-12-31',
      alternative: {
        statement: 'Previous synthetic version.',
        source: base.source,
        valid_to: '2098-12-31',
      },
    },
  ];
  const writes: { id: string; body: Record<string, unknown> }[] = [];
  let fail = true;
  await page.route('**/api/review**', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    if (!new URL(route.request().url()).pathname.startsWith('/api/')) return route.fallback();
    if (route.request().method() === 'GET') return route.fulfill({ json: cards });
    const id = new URL(route.request().url()).pathname.split('/').pop()!;
    writes.push({ id, body: route.request().postDataJSON() });
    return route.fulfill(
      fail
        ? { status: 422, json: { detail: 'Synthetic validation failure' } }
        : { json: { status: 'approved' } },
    );
  });
  await page.goto('/review');
  const change = page.locator('#expiry-change');
  const clear = page.locator('#expiry-clear');
  await expect(change).toContainText('Valid until 31 December 2099');
  await expect(page.locator('#expiry-comparison')).toContainText('Valid until 31 December 2098');
  await page.locator('#expiry-hint').getByRole('button', { name: 'End date warning' }).focus();
  await expect(page.getByRole('tooltip')).toContainText('Check the source and confirm');
  await page.keyboard.press('Escape');
  await change.getByLabel('End date', { exact: true }).fill('2099-06-30');
  await clear.getByRole('button', { name: 'No end date', exact: true }).click();
  await expect(page.getByRole('button', { name: /Approve .* facts/ })).toHaveCount(0);
  expect(writes).toEqual([]);
  await change.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(change.getByRole('alert')).toBeVisible();
  await expect(change.getByLabel('End date', { exact: true })).toHaveValue('2099-06-30');
  expect(writes[0].body.valid_to).toBe('2099-06-30');
  fail = false;
  await clear.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect.poll(() => writes.length).toBe(2);
  expect(writes[1].body.valid_to).toBe('');
});

test('C-35 Knowledge shows expiry years in list and detail without guessing missing metadata', async ({
  page,
}) => {
  const base = createWorkspace('running-club').knowledge[0];
  const items = [
    {
      ...base,
      item_id: 'dated',
      title: 'Synthetic expiry',
      statement: 'Synthetic fact.',
      valid_to: '2099-12-31',
      status: 'current',
      tab: 'rules',
    },
    {
      ...base,
      item_id: 'undated',
      title: 'Synthetic dated statement',
      statement: 'Deadline December 4.',
      valid_to: null,
      status: 'current',
      tab: 'rules',
    },
    {
      ...base,
      item_id: 'legacy',
      title: 'Synthetic older server',
      valid_to: undefined,
      status: 'current',
      tab: 'rules',
    },
  ];
  await page.route('**/api/knowledge**', (route) => {
    const id = new URL(route.request().url()).pathname.split('/')[3];
    return route.fulfill({ json: id ? items.find((item) => item.item_id === id) : items });
  });
  await page.goto('/knowledge');
  await expect(page.getByText('Valid until 31 December 2099', { exact: true })).toBeVisible();
  await expect(page.getByText('No end date', { exact: true })).toBeVisible();
  await expect(
    page.getByText('End date unavailable on this server', { exact: true }),
  ).toBeVisible();
  const row = page.locator('.knowledge-row').filter({ hasText: 'Synthetic dated statement' });
  const rowHeight = (await row.boundingBox())!.height;
  const rowWarning = row.getByRole('button', { name: 'End date warning' });
  await expect(row.locator('.knowledge-status-line')).toContainText('Current');
  await expect(
    row.locator('.knowledge-status-line').getByRole('button', { name: 'End date warning' }),
  ).toBeVisible();
  await rowWarning.focus();
  await expect(page.getByRole('tooltip')).toContainText('Check the source');
  expect(Math.abs((await row.boundingBox())!.height - rowHeight)).toBeLessThan(1);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toHaveCount(0);
  await page.getByRole('link', { name: 'Synthetic expiry', exact: true }).click();
  await expect(page.locator('.fact-statement')).toContainText('Valid until 31 December 2099');
  await page.goto('/knowledge/undated');
  const warning = page.locator('.fact-statement').getByRole('button', { name: 'End date warning' });
  await warning.focus();
  await expect(page.getByRole('tooltip')).toContainText('Check the source and confirm');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toHaveCount(0);
  await warning.click();
  await expect(page.getByRole('tooltip')).toBeVisible();
});

test('C-35 adviser can read expiry but cannot clear or approve it', async ({ page }) => {
  const workspace = createWorkspace('running-club');
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        user: workspace.members[0],
        role: 'adviser',
        club: clubs[0],
        counts: { overdue_events: 0, review: 1, reminders: 0 },
      },
    }),
  );
  const card = {
    ...workspace.review.find((card) => card.type === 'fact')!,
    id: 'read-only-expiry',
    valid_to: '2099-12-31',
  };
  const writes: string[] = [];
  await page.route('**/api/review**', (route) => {
    if (new URL(route.request().url()).pathname === '/api/review/deadlines')
      return route.fulfill({ json: [] });
    if (!new URL(route.request().url()).pathname.startsWith('/api/')) return route.fallback();
    if (route.request().method() !== 'GET') writes.push(route.request().method());
    return route.fulfill({ json: [card] });
  });
  await page.goto('/review');
  await expect(page.getByText('Valid until 31 December 2099', { exact: true })).toBeVisible();
  await expect(page.getByLabel('End date', { exact: true })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'No end date', exact: true })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Approve', exact: true })).toHaveCount(0);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect(writes).toEqual([]);
});

test('HTTP chat links have compact labels and retain full form destinations', async ({ page }) => {
  const url = 'https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=SYNTHETIC_123&lang=en';
  let calls = 0;
  await page.route('**/api/chat/ask', (route) =>
    route.fulfill({
      json:
        ++calls === 1
          ? {
              known: true,
              text: `Event proposal form: ${url}.`,
              basis: 'single_source',
              citations: ['kh-wire-example'],
            }
          : {
              known: false,
              text: `Check this form: ${url}.`,
              basis: 'none',
              citations: [],
              ask: { who: 'Example office', role: null },
              look_in: null,
            },
    }),
  );
  await stubChatLibrary(page);
  await page.goto('/chat');
  for (const message of ['Give me the proposal link', 'Which form should I check?']) {
    await page.getByLabel('Ask your club', { exact: true }).fill(message);
    await page.getByRole('button', { name: 'Ask ClubOps', exact: true }).click();
    const link = page
      .locator('.reply-content')
      .last()
      .getByRole('link', { name: 'forms.cloud.microsoft/\u2026', exact: true });
    await expect(link).toHaveAttribute('href', url);
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    await expect(link).toHaveAttribute('title', url);
  }
});

test('HTTP chat keeps the page and composer still while messages scroll', async ({ page }) => {
  let release: (() => void) | undefined;
  let hold: Promise<void> | undefined;
  await page.route('**/api/chat/ask', async (route) => {
    if (hold) await hold;
    await route.fulfill({
      json: {
        known: true,
        basis: 'single_source',
        citations: ['kh-wire-example'],
        text: 'Synthetic event guidance for the club. '.repeat(30),
      },
    });
  });
  await stubChatLibrary(page);
  await page.goto('/chat');
  const input = page.getByLabel('Ask your club', { exact: true });
  const send = page.getByRole('button', { name: 'Ask ClubOps', exact: true });
  const still = async () => {
    await expect.poll(() => page.evaluate(() => Math.round(window.scrollY))).toBe(0);
    expect(
      await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1),
    ).toBe(true);
    const box = await input.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.y + box!.height).toBeLessThan(page.viewportSize()!.height);
  };
  await still();
  await input.fill('First synthetic question');
  await send.click();
  await expect(page.locator('.reply-content')).toHaveCount(1);
  await expect(page.locator('.thinking')).toHaveCount(0);
  const initial = (await page.locator('.chat-compose').boundingBox())!;
  for (let i = 0; i < 3; i++) {
    hold = new Promise<void>((resolve) => {
      release = resolve;
    });
    await input.fill(`Synthetic question ${i}`);
    await send.click();
    await still();
    expect(
      Math.abs((await page.locator('.chat-compose').boundingBox())!.y - initial.y),
    ).toBeLessThan(2);
    release!();
    hold = undefined;
    await expect(page.locator('.reply-content')).toHaveCount(i + 2);
    await expect(page.locator('.thinking')).toHaveCount(0);
    await still();
    expect(
      Math.abs((await page.locator('.chat-compose').boundingBox())!.y - initial.y),
    ).toBeLessThan(2);
  }
  const messages = page.locator('.chat-messages');
  expect(await messages.evaluate((el) => el.scrollHeight > el.clientHeight)).toBe(true);
  hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await input.fill('Another synthetic question');
  await send.click();
  await expect(page.locator('.thinking')).toHaveCount(1);
  await messages.hover();
  await page.mouse.wheel(0, -10000);
  await expect.poll(() => messages.evaluate((el) => el.scrollTop)).toBe(0);
  release!();
  hold = undefined;
  await expect(page.locator('.reply-content')).toHaveCount(5);
  await expect(page.locator('.thinking')).toHaveCount(0);
  await expect.poll(() => messages.evaluate((el) => el.scrollTop)).toBe(0);
  await still();
  await page.setViewportSize({ width: page.viewportSize()!.width, height: 480 });
  await still();
});
