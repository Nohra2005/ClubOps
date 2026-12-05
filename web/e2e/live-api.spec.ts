/** Real local API, cookies, SQLite and planner; synthetic people and scripted model, no interceptions. */
import { expect, test } from '@playwright/test';
import { writeFile } from 'node:fs/promises';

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
  // F-592: open points are plan notes and never block approval; there is no "Before you approve" box.
  await expect(page.getByRole('region', { name: 'Before you approve' })).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Plan notes' })).toBeVisible();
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
  await expect(
    page.getByRole('heading', { name: 'Approved knowledge', exact: true }),
  ).toBeVisible();
  await expect(page.getByText('Questions for the outgoing cabinet', { exact: true })).toHaveCount(
    0,
  );
  const guideResponse = page.waitForResponse('**/api/handover/events');
  await page.getByRole('combobox', { name: /Guide for/ }).selectOption('events');
  expect((await guideResponse).ok()).toBe(true);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.goto('/settings');
  await expect(page.getByText('AI calls', { exact: true })).toBeVisible();
  await expect(page.getByText('Cost per successful recorded plan', { exact: true })).toBeVisible();
  await page.locator('.user-menu > summary').click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  expect((await context.request.get('/api/me')).status()).toBe(401);
});

test('C-53 stale approval is blocked and the current revision can be reviewed and approved', async ({
  page,
  context,
  browser,
}, testInfo) => {
  const started = Date.now();
  const headers = { 'X-Requested-With': 'ClubOps' };
  expect(
    (
      await context.request.post('/api/auth/dev', {
        headers,
        data: { email: 'president@example.com' },
      })
    ).ok(),
  ).toBe(true);
  await page.goto('/events/new');
  await page.getByLabel('Describe your event').fill('Synthetic campus fun run on Green Field');
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeVisible();
  const eventId = new URL(page.url()).pathname.split('/').at(-1)!;
  const read = async () => await (await context.request.get(`/api/events/${eventId}`)).json();
  const calendar = async () =>
    (await (await context.request.get('/api/calendar?month=2026-11')).json()).items.filter(
      (item: { event_id: string }) => item.event_id === eventId,
    );
  const original = await read();
  const other = await browser.newContext({ baseURL: 'http://127.0.0.1:5175' });
  try {
    expect(
      (
        await other.request.post('/api/auth/dev', {
          headers,
          data: { email: 'president@example.com' },
        })
      ).ok(),
    ).toBe(true);
    expect(
      (
        await other.request.patch(`/api/events/${eventId}`, {
          headers,
          data: { fields: { venue: 'Synthetic revised field' } },
        })
      ).ok(),
    ).toBe(true);
    const rebuild = await other.request.post(`/api/events/${eventId}/rebuild`, { headers });
    expect(rebuild.ok()).toBe(true);
    const { run_id } = await rebuild.json();
    await expect
      .poll(async () => (await (await other.request.get(`/api/runs/${run_id}`)).json()).status)
      .toBe('done');
    const current = await read();
    expect(current.revision).toBeGreaterThan(original.revision);
    expect(current.status).toBe('planned');
    expect(await calendar()).toEqual([]);
    const syncBefore = await (await context.request.get('/api/calendar/sync')).json();
    const rejected = page.waitForResponse(
      (response) =>
        response.url().endsWith(`/events/${eventId}/approve-plan`) &&
        response.request().method() === 'POST',
    );
    await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
    expect((await rejected).status()).toBe(409);
    await expect(page.getByRole('alert')).toContainText('changed in another session');
    await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeDisabled();
    expect(await read()).toEqual(current);
    expect(await calendar()).toEqual([]);
    expect(await (await context.request.get('/api/calendar/sync')).json()).toEqual(syncBefore);
    await page.getByRole('button', { name: 'Load latest revision' }).click();
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(page.getByRole('heading', { name: current.title, exact: true })).toBeVisible();
    await expect(page.locator('.event-facts')).toContainText(current.venue);
    await expect(page.locator('.page-heading')).not.toContainText(/Revision \d/);
    const accepted = page.waitForResponse(
      (response) =>
        response.url().endsWith(`/events/${eventId}/approve-plan`) &&
        response.request().method() === 'POST',
    );
    await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
    const approval = await accepted;
    expect(approval.request().postDataJSON().revision).toBe(current.revision);
    // the approval names the plan it saw, not only the revision (D-234)
    expect(approval.request().postDataJSON().plan_sha256).toBe((await read()).plan_sha256);
    expect(approval.ok()).toBe(true);
    await expect(page.getByText('Approved by Synthetic President', { exact: true })).toBeVisible();
    await page.reload();
    await expect(page.getByText('Approved by Synthetic President', { exact: true })).toBeVisible();
    const final = await read();
    expect(final.revision).toBe(current.revision);
    expect(final.status).toBe('approved');
    expect(final.tasks).toEqual(current.tasks);
    const savedCalendar = await calendar();
    expect(savedCalendar.length).toBeGreaterThan(0);
    expect(new Set(savedCalendar.map((item: { item_id: string }) => item.item_id)).size).toBe(
      savedCalendar.length,
    );
    const receipt = JSON.stringify(
      {
        project: testInfo.project.name,
        synthetic: true,
        original_revision: original.revision,
        reviewed_revision: current.revision,
        final_revision: final.revision,
        stale_status: 409,
        stale_calendar_items: 0,
        stale_sync_unchanged: true,
        final_status: final.status,
        task_count: final.tasks.length,
        calendar_count: savedCalendar.length,
        elapsed_ms: Date.now() - started,
        external_provider_configured: false,
      },
      null,
      2,
    );
    const receiptPath = testInfo.outputPath('c53-state-receipt.json');
    await writeFile(receiptPath, receipt);
    await testInfo.attach('c53-state-receipt', {
      path: receiptPath,
      contentType: 'application/json',
    });
  } finally {
    await other.close();
  }
});

test('live Settings shows no demo-only forwarding panel, and the inbox link opens the real section (F-698)', async ({
  page,
  context,
}) => {
  await context.request.post('/api/auth/dev', {
    headers: { 'X-Requested-With': 'ClubOps' },
    data: { email: 'president@example.com' },
  });
  await page.goto('/settings');
  await expect(
    page.getByRole('heading', { name: 'Manual email notes', exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('region', { name: 'Forwarding setup' })).toHaveCount(0);
  await expect(page.getByText('not available on this server')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Manual email notes' })).toHaveAttribute(
    'href',
    '#inbox',
  );
});

test('the adviser calendar makes no cabinet-only sync request (F-698)', async ({
  page,
  context,
}, info) => {
  const adviser = `setup-${info.project.name === 'phone' ? 'phone' : 'desktop'}-adviser@example.com`;
  await context.request.post('/api/auth/dev', {
    headers: { 'X-Requested-With': 'ClubOps' },
    data: { email: adviser },
  });
  const refused: string[] = [];
  page.on('response', (r) => {
    if (r.url().includes('/api/') && r.status() === 403) refused.push(r.url());
  });
  await page.goto('/calendar');
  await expect(page.getByRole('button', { name: 'Today' })).toBeVisible();
  expect(refused).toEqual([]);
});

test('a request after the session ends goes to the sign-in page (F-698)', async ({
  page,
  context,
}) => {
  await context.request.post('/api/auth/dev', {
    headers: { 'X-Requested-With': 'ClubOps' },
    data: { email: 'president@example.com' },
  });
  await page.goto('/knowledge');
  await expect(page.getByRole('heading', { name: 'Knowledge', exact: true })).toBeVisible();
  await context.clearCookies();
  // The page's own first request is refused and it moves to /login, which can abort this navigation.
  await page.goto('/review').catch(() => undefined);
  await expect(page).toHaveURL(/\/login$/);
});
