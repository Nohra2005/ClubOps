/** Live handover with the production app factory, real cookies and SQLite, and synthetic accounts.
 * Google credentials are substituted by the local test server, with no external e-mail or model calls. */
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

test('a president starts a handover and hands one role over at once, on the server', async ({
  page,
  context,
  browser,
}, testInfo) => {
  testInfo.setTimeout(90_000);
  const club = `turnover-${testInfo.project.name}`;
  const president = `${club}@example.com`;
  const outgoing = `${club}-treasurer@example.com`;
  const incoming = `${club}-next-treasurer@example.com`;
  const arriving = await browser.newContext();
  const requestData = { headers: csrf, data: { email: incoming } };
  const request = await arriving.request.post('/api/clubs/requests', {
    headers: csrf,
    data: { email: incoming, name: 'Synthetic Incoming Treasurer', club_name: `Old ${club}` },
  });
  expect(request.status()).toBe(201);
  const { id } = await request.json();
  const admin = await person(browser, 'admin@example.com');
  const rejection = await admin.request.post(`/api/admin/requests/${id}/reject`, {
    headers: csrf,
    data: { reason: 'Synthetic duplicate club request.' },
  });
  expect(rejection.status()).toBe(200);
  await admin.close();
  const previous = await arriving.request.post('/api/clubs/requests/mine', requestData);
  expect((await previous.json()).status).toBe('rejected');

  await signIn(context.request, president);
  const leaving = await person(browser, outgoing);
  expect((await leaving.request.get('/api/me')).status()).toBe(200);

  await page.goto('/settings/turnover');
  await expect(page.getByLabel('Term name', { exact: true })).toHaveCount(0); // no whole-cabinet form
  await page
    .getByRole('button', { name: /Start handover for Synthetic Outgoing Treasurer/ })
    .click();
  await expect(page.getByRole('heading', { name: 'Handover: Treasurer' })).toBeVisible();

  // Nothing changes until the hand over is confirmed.
  await page.getByLabel('Successor name').fill('Synthetic Incoming Treasurer');
  await page.getByLabel('Successor Google email').fill(incoming);
  await page.getByRole('button', { name: /^Invite Synthetic Incoming Treasurer/ }).click();
  await expect(page.getByRole('heading', { name: 'Invitation sent' })).toBeVisible();
  expect((await leaving.request.get('/api/me')).status()).toBe(200); // still in place
  const link = (await page.locator('code').innerText()).trim();
  const token = new URL(link, 'http://localhost').searchParams.get('token');

  // The invitee accepts in their own browser (the dev sign-in stands in for Google): the role changes hands at
  // once and they are signed in (D-405). The outgoing officer is not asked again.
  const fallback = await arriving.request.post('/api/clubs/requests/mine', requestData);
  expect(fallback.status()).toBe(404);
  const invitePage = await arriving.newPage();
  const inviteUrl = new URL(link, page.url());
  await invitePage.goto(inviteUrl.pathname + inviteUrl.search);
  await expect(
    invitePage.getByRole('heading', { name: /You're invited to become Treasurer/ }),
  ).toBeVisible();
  const accept = await arriving.request.post('/api/handover-invites/accept', {
    headers: csrf,
    data: { token, credential: `dev:${incoming}` },
  });
  expect(accept.status()).toBe(200);
  expect((await accept.json()).status).toBe('done');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Handed over' })).toBeVisible();

  // The president stayed; the outgoing treasurer's session ended and cannot return.
  expect((await context.request.get('/api/me')).status()).toBe(200);
  expect((await leaving.request.get('/api/me')).status()).toBe(401);
  const relogin = await leaving.request.post('/api/auth/dev', {
    headers: csrf,
    data: { email: outgoing },
  });
  expect(relogin.status()).toBe(403);
  await leaving.close();

  const me = await (await arriving.request.get('/api/me')).json();
  expect(me.role).toBe('treasurer');
  expect(me.user.name).toBe('Synthetic Incoming Treasurer');
  await invitePage.goto('/events');
  await expect(invitePage.getByRole('heading', { name: 'Events', exact: true })).toBeVisible();
  await arriving.close();
});
