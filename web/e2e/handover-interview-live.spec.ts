/** C-55 against the real local API, cookies and SQLite; synthetic people and a scripted model. */
import { expect, test, type BrowserContext } from '@playwright/test';

const headers = { 'X-Requested-With': 'ClubOps' };
const answer = 'The synthetic receipts are kept in the blue folder.';

async function signIn(context: BrowserContext, email: string) {
  expect((await context.request.post('/api/auth/dev', { headers, data: { email } })).ok()).toBe(
    true,
  );
}

test('two officers of one role are interviewed separately and answers wait in Review', async ({
  page,
  context,
}, info) => {
  const club = `handover-${info.project.name}`;
  const start = (name: string) =>
    page.getByRole('button', { name: `Start handover for ${name}`, exact: true });
  const questions = page.locator('.interview-question');

  await signIn(context, `${club}@example.com`);
  await page.goto('/settings/turnover');
  await start('Synthetic First Treasurer').click();
  await expect(questions).toHaveCount(3);
  await expect(page.getByText("We couldn't prepare the full interview.")).toHaveCount(0);
  await page.goto('/settings/turnover');
  await start('Synthetic Second Treasurer').click();
  await expect(page.getByText('Synthetic Second Treasurer ·', { exact: false })).toBeVisible();

  await signIn(context, `${club}-second@example.com`);
  await page.goto('/handover');
  await page.getByRole('link', { name: 'Continue your handover', exact: true }).click();
  const box = questions.first().locator('textarea');
  await expect(box).toHaveAttribute('maxlength', '1500');
  await box.fill(answer);
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByText('Thanks. 1 answer sent.', { exact: true })).toBeVisible();
  const review = await context.request.get('/api/review');
  expect(await review.text()).toContain('blue folder');
  expect(((await review.json()) as unknown[]).length).toBe(1);

  // The other officer still has their own open questions.
  await signIn(context, `${club}-first@example.com`);
  await page.goto('/handover');
  await page.getByRole('link', { name: 'Continue your handover', exact: true }).click();
  await expect(page.getByText('Synthetic First Treasurer ·', { exact: false })).toBeVisible();
  await expect(questions).toHaveCount(3);
});
