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

  // The invitee accepts (the dev sign-in stands in for Google), then the outgoing officer leaves.
  const accept = await context.request.post('/api/handover-invites/accept', {
    headers: csrf,
    data: { token, credential: `dev:${incoming}` },
  });
  expect(accept.status()).toBe(200);
  expect((await leaving.request.get('/api/me')).status()).toBe(200);
  await page.getByRole('button', { name: 'Check again' }).click();
  await expect(page.getByRole('heading', { name: /accepted$/ })).toBeVisible();
  await page.getByRole('button', { name: /^Hand over to Synthetic Incoming Treasurer/ }).click();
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

  const arriving = await person(browser, incoming);
  const me = await (await arriving.request.get('/api/me')).json();
  expect(me.role).toBe('treasurer');
  expect(me.user.name).toBe('Synthetic Incoming Treasurer');
  await arriving.close();
});
