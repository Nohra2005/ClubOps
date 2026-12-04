/** J-38 platform admin, live: the production app factory, real cookies and SQLite, synthetic accounts and no
 * interception. Sign-in is the local dev route; no Google or Gmail call leaves the test (the inbox is not
 * connected, so decision e-mails are recorded as not sent). */
import { expect, test, type APIRequestContext } from '@playwright/test';

const csrf = { 'X-Requested-With': 'ClubOps' };
const ADMIN = 'admin@example.com';

async function signIn(request: APIRequestContext, email: string) {
  const login = await request.post('/api/auth/dev', { headers: csrf, data: { email } });
  expect(login.status(), email).toBe(200);
}

async function askForClub(request: APIRequestContext, email: string, club: string) {
  const asked = await request.post('/api/clubs/requests', {
    headers: csrf,
    data: { name: 'Synthetic Founder', club_name: club, email },
  });
  expect(asked.status()).toBe(201);
}

test('the admin approves one club and rejects another with a reason', async ({
  page,
  context,
  browser,
}, testInfo) => {
  testInfo.setTimeout(90_000);
  const tag = testInfo.project.name;
  const stranger = await browser.newContext();
  await askForClub(stranger.request, `founder-${tag}@example.com`, `Synthetic Chess ${tag}`);
  await askForClub(stranger.request, `rival-${tag}@example.com`, `Synthetic Duplicate ${tag}`);

  // Signing in with the admin address opens the dashboard, not a club.
  await page.goto('/login');
  await page.getByLabel('Development email').fill(ADMIN);
  await page.getByRole('button', { name: 'Sign in locally' }).click();
  await expect(page).toHaveURL(/\/admin\/overview$/);
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible();

  await page.goto('/admin/requests');
  const chess = page.locator('article', { hasText: `Synthetic Chess ${tag}` });
  await chess.getByRole('button', { name: 'Approve' }).click();
  const approve = page.getByRole('dialog', { name: `Approve Synthetic Chess ${tag}` });
  await expect(approve.getByRole('button', { name: 'Approve and e-mail' })).toBeDisabled();
  await approve.getByRole('checkbox').check();
  await approve.getByRole('button', { name: 'Approve and e-mail' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'e-mail was not sent' })).toBeVisible();

  const rival = page.locator('article', { hasText: `Synthetic Duplicate ${tag}` });
  await rival.getByRole('button', { name: 'Reject' }).click();
  const reject = page.getByRole('dialog', { name: `Reject Synthetic Duplicate ${tag}` });
  await expect(reject.getByRole('button', { name: 'Reject and e-mail' })).toBeDisabled();
  await reject.getByLabel('Reason').fill('Synthetic reason: this club already exists.');
  await reject.getByRole('button', { name: 'Reject and e-mail' }).click();
  await expect(rival).toHaveCount(0);

  await page.getByRole('button', { name: 'Decided' }).click();
  await expect(
    page.getByText('Reason: Synthetic reason: this club already exists.').first(),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Resend e-mail' }).first()).toBeVisible();

  // The new president signs in to their club; the rejected person reads the reason on Login.
  await signIn(stranger.request, `founder-${tag}@example.com`);
  const me = await (await stranger.request.get('/api/me')).json();
  expect(me.club.name).toBe(`Synthetic Chess ${tag}`);
  const login = await browser.newPage();
  await login.goto('/login');
  await login.getByLabel('Development email').fill(`rival-${tag}@example.com`);
  await login.getByRole('button', { name: 'Sign in locally' }).click();
  await expect(login.getByRole('alert')).toContainText('this club already exists');
  await login.close();
  await stranger.close();
  await context.clearCookies();
});

test('the admin renames, archives and restores a club; a member never reaches admin', async ({
  page,
  context,
  browser,
}, testInfo) => {
  testInfo.setTimeout(90_000);
  const club = `admin-club-${testInfo.project.name}`;
  const member = await browser.newContext();
  await signIn(member.request, `${club}@example.com`);
  const memberPage = await member.newPage();
  const memberErrors: string[] = [];
  memberPage.on('console', (m) => m.type() === 'error' && memberErrors.push(m.text()));
  memberPage.on('pageerror', (e) => memberErrors.push(e.message));
  await memberPage.goto('/admin');
  await expect(memberPage).toHaveURL(/\/events$/);
  await expect(memberPage.getByRole('heading', { level: 1 })).toBeVisible();
  expect(memberErrors.filter((e) => e.includes('App context'))).toEqual([]);

  await signIn(context.request, ADMIN);
  await page.goto('/admin/clubs');
  await page.getByLabel('Search clubs').fill(club);
  await page.getByRole('link', { name: /Admin Club/ }).click();
  await page.getByRole('button', { name: 'Rename' }).click();
  await page.getByLabel('Club name').fill(`Synthetic Renamed ${testInfo.project.name}`);
  await page.getByRole('dialog').getByRole('button', { name: 'Rename' }).click();
  await expect(
    page.getByRole('heading', { name: `Synthetic Renamed ${testInfo.project.name}` }),
  ).toBeVisible();
  expect((await (await member.request.get('/api/me')).json()).club.name).toBe(
    `Synthetic Renamed ${testInfo.project.name}`,
  );

  // The president can't be removed; archiving ends the member's session at once.
  const rows = page.locator('.document-row');
  await expect(rows.filter({ hasText: 'Synthetic Admin Club President' })).toContainText(
    'President',
  );
  await expect(
    rows
      .filter({ hasText: 'Synthetic Admin Club President' })
      .getByRole('button', { name: 'Remove' }),
  ).toHaveCount(0);
  await page.getByRole('button', { name: 'Archive' }).click();
  await page.getByLabel('Reason').fill('Synthetic archive reason.');
  await page.getByRole('button', { name: 'Archive club' }).click();
  await expect(page.getByRole('button', { name: 'Restore' })).toBeVisible();
  expect([401, 403]).toContain((await member.request.get('/api/me')).status());
  expect(
    (
      await member.request.post('/api/auth/dev', {
        headers: csrf,
        data: { email: `${club}-treasurer@example.com` },
      })
    ).status(),
  ).toBe(403);

  await page.getByRole('button', { name: 'Restore' }).click();
  await page.getByRole('button', { name: 'Restore club' }).click();
  await expect(page.getByRole('button', { name: 'Archive' })).toBeVisible();
  await signIn(member.request, `${club}-treasurer@example.com`);

  await page.goto('/admin/activity');
  await expect(page.getByText('Archived a club').first()).toBeVisible();
  await expect(page.getByText('Restored a club').first()).toBeVisible();
  await member.close();
});
