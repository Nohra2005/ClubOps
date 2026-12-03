/** C-39 live turnover: production app factory, real cookies and SQLite; synthetic accounts, no interception.
 * No invitation, e-mail, Google or model call happens: sign-in is the local dev route. */
import { expect, test, type APIRequestContext, type Browser } from '@playwright/test';

const csrf = { 'X-Requested-With': 'ClubOps' };

async function signIn(request: APIRequestContext, email: string) {
  const login = await request.post('/api/auth/dev', { headers: csrf, data: { email } });
  expect(login.status(), email).toBe(200);
}
async function person(browser: Browser, email: string) {
  const context = await browser.newContext();
  await signIn(context.request, email);
  return context;
}

test('a president prepares, reviews and activates the next cabinet on the server', async ({
  page,
  context,
  browser,
}, testInfo) => {
  testInfo.setTimeout(90_000);
  const club = `turnover-${testInfo.project.name}`;
  const president = `${club}@example.com`;
  const outgoing = `${club}-treasurer@example.com`;
  const incoming = `${club}-next-treasurer@example.com`;
  const label = `Synthetic term ${testInfo.project.name}`;
  await signIn(context.request, president);
  const leaving = await person(browser, outgoing);
  expect((await leaving.request.get('/api/me')).status()).toBe(200);

  await page.goto('/settings/turnover');
  await expect(page.getByText('Saved on the server.', { exact: false })).toBeVisible();
  await expect(page.getByText('Term activation is not available yet.')).toHaveCount(0);
  await page.getByLabel('Term name', { exact: true }).fill(label);
  // The live server's clock is 1 Oct 2026 (tests/live_web_api.py); dates are checked there.
  await page.getByLabel('Starts', { exact: true }).fill('2026-10-01');
  await page.getByLabel('Ends', { exact: true }).fill('2027-06-30');
  const first = page.getByRole('group', { name: 'Officer 1', exact: true });
  await first.getByLabel('Name', { exact: true }).fill('Synthetic Turnover President');
  await first.getByLabel('Google email', { exact: true }).fill(president);
  await expect(first.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('president');
  await page.getByRole('button', { name: 'Add officer', exact: true }).click();
  const second = page.getByRole('group', { name: 'Officer 2', exact: true });
  await second.getByLabel('Name', { exact: true }).fill('Synthetic Incoming Treasurer');
  await second.getByLabel('Google email', { exact: true }).fill(incoming);
  await second.getByRole('combobox', { name: 'Role', exact: true }).selectOption('treasurer');
  await page.getByRole('button', { name: 'Save and review', exact: true }).click();
  await expect(page.getByRole('heading', { name: label, exact: true })).toBeVisible();

  // Saved on the server, and the current cabinet is unchanged until activation.
  const saved = await (await context.request.get('/api/turnover')).json();
  expect(saved.draft.phase).toBe('draft');
  expect(saved.active).toBeNull();
  expect((await leaving.request.get('/api/me')).status()).toBe(200);
  await page.reload();
  await expect(page.getByRole('heading', { name: label, exact: true })).toBeVisible();

  await page
    .getByRole('checkbox', {
      name: 'I reviewed the incoming cabinet, vacancies and outstanding work.',
    })
    .check();
  await page.getByRole('button', { name: 'Mark ready', exact: true }).click();
  await expect(page.getByText('Ready to activate', { exact: true })).toBeVisible();

  // A stale or forged activation is refused by the server; nothing changes.
  const ready = await (await context.request.get('/api/turnover')).json();
  const stale = await context.request.post('/api/turnover/activate', {
    headers: csrf,
    data: { draft_id: ready.draft.id, revision: ready.revision - 1, request_id: 'stale-request-1' },
  });
  expect(stale.status()).toBe(409);
  const forged = await leaving.request.post('/api/turnover/activate', {
    headers: csrf,
    data: { draft_id: ready.draft.id, revision: ready.revision, request_id: 'forged-request-1' },
  });
  expect(forged.status()).toBe(403);

  await page.getByRole('button', { name: 'Activate term', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Activate this cabinet?' });
  await expect(dialog).toContainText('signed out');
  await dialog.getByLabel('Type the term name to confirm').fill(label);
  await dialog.getByRole('button', { name: 'Confirm activation', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: `Active term: ${label}`, exact: true }),
  ).toBeVisible();
  await page.getByText('Previous cabinet', { exact: true }).click();
  await expect(page.locator('.turnover-roster').last()).toContainText(
    'Synthetic Outgoing Treasurer',
  );

  // The president stayed and keeps a session; the outgoing treasurer's session ended on the server.
  expect((await context.request.get('/api/me')).status()).toBe(200);
  expect((await leaving.request.get('/api/me')).status()).toBe(401);
  const relogin = await leaving.request.post('/api/auth/dev', {
    headers: csrf,
    data: { email: outgoing },
  });
  expect(relogin.status()).toBe(403);
  await leaving.close();

  // Activating the old draft again cannot switch a second time.
  const again = await context.request.post('/api/turnover/activate', {
    headers: csrf,
    data: { draft_id: ready.draft.id, revision: ready.revision, request_id: 'second-request-1' },
  });
  expect(again.status()).toBe(409);

  // The incoming officer signs in and sees their term introduction once.
  const arriving = await person(browser, incoming);
  const arrivingPage = await arriving.newPage();
  await arrivingPage.goto('/events');
  const arrival = arrivingPage.getByRole('region', { name: 'Your new cabinet term' });
  await expect(arrival).toContainText(label);
  await expect(arrival).toContainText('Treasurer');
  await arrival.getByRole('button', { name: 'Continue to workspace', exact: true }).click();
  await expect(arrival).toHaveCount(0);
  await arrivingPage.reload();
  await expect(arrivingPage.getByRole('heading', { name: 'Events' }).first()).toBeVisible();
  await expect(arrival).toHaveCount(0);
  const me = await (await arriving.request.get('/api/me')).json();
  expect(me.term).toMatchObject({ label, officer: true, acknowledged: true });
  await arriving.close();

  // The president's own introduction is separate: one officer never acknowledges for another.
  expect((await (await context.request.get('/api/me')).json()).term.acknowledged).toBe(false);
});
