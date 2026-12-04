import { expect, test, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { createWorkspace } from '../src/api/fixtures';
import { applyTurnover, initialTurnover } from '../src/turnover/model';

const answer =
  'Morgan Example: morgan@example.com, +000 123 456, https://example.com/club\nThe files are in the club folder.';
const term = {
  label: 'Synthetic next term',
  start_date: '2027-01-01',
  end_date: '2027-06-30',
  officers: [
    { name: 'Incoming Example', email: 'incoming@example.com', role: 'president' as const },
  ],
};
async function seed(page: Page) {
  const w = createWorkspace('running-club');
  w.turnover = applyTurnover(initialTurnover(), w.members, w.members[0], {
    kind: 'save',
    revision: 0,
    input: term,
  }).state;
  await page.addInitScript((value) => {
    if (!localStorage.getItem('clubops.demo.workspace.v1.running-club'))
      localStorage.setItem('clubops.demo.workspace.v1.running-club', JSON.stringify(value));
  }, w);
}
async function start(page: Page, scenario = '') {
  await page.goto('/settings/turnover' + (scenario ? `?scenario=${scenario}` : ''));
  await page.getByRole('button', { name: /Start handover for Alex Morgan, President/ }).click();
  await expect(
    page.getByRole('heading', { name: 'Handover: President', exact: true }),
  ).toBeVisible();
  await expect(page.locator('.interview-question')).toHaveCount(5);
}
async function snapshot(page: Page) {
  return page.evaluate(() =>
    JSON.parse(localStorage.getItem('clubops.demo.workspace.v1.running-club')!),
  );
}

test('one form sends two answers, skips the rest, bounds follow-ups and keeps Review separate', async ({
  page,
}, info) => {
  await page.goto('/settings/turnover');
  await page.getByLabel('Term name').fill(term.label);
  await page.getByLabel('Starts', { exact: true }).fill(term.start_date);
  await page.getByLabel('Ends', { exact: true }).fill(term.end_date);
  await page.getByLabel('Name', { exact: true }).fill('Incoming Example');
  await page.getByLabel('Google email', { exact: true }).fill('incoming@example.com');
  await page.getByRole('button', { name: 'Save and review', exact: true }).click();
  await page.getByRole('button', { name: /Start handover for Alex Morgan, President/ }).click();
  await expect(page.locator('.interview-question')).toHaveCount(5);
  await expect(page.getByRole('button', { name: 'Send answers', exact: true })).toHaveCount(1);
  await expect(page.getByRole('button', { name: /^Skip/ })).toHaveCount(0);
  const before = await snapshot(page);
  await page.locator('.interview-question textarea').nth(0).fill(answer);
  await page
    .locator('.interview-question textarea')
    .nth(1)
    .fill('Keep the outstanding club commitment visible.');
  await page.reload();
  await expect(page.locator('.interview-question textarea').nth(0)).toHaveValue(answer);
  await page.screenshot({
    path: `../output/c55-visual/${info.project.name}-questions.png`,
    fullPage: true,
  });
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByText('Thanks. 2 answers sent.', { exact: true })).toBeVisible();
  await expect(page.getByText('Follow-up round 2 of 3', { exact: false })).toBeVisible();
  await expect(page.locator('.interview-question textarea')).toHaveValue('');
  const after = await snapshot(page);
  expect(after.review.length - before.review.length).toBe(2);
  expect(after.knowledge).toEqual(before.knowledge);
  expect(after.review.slice(-2).every((r: { status: string }) => r.status === 'pending')).toBe(
    true,
  );
  expect(after.review.at(-2).statement).toBe(answer);
  for (const round of [2, 3]) {
    await page.locator('.interview-question textarea').fill(`Synthetic follow-up ${round}.`);
    await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  }
  await expect(page.getByRole('heading', { name: 'All done', exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Read the role reference', exact: true }).click();
  const open = page.getByRole('region', { name: 'Still open from the handover' });
  await expect(open.locator('li')).toHaveCount(3);
  await expect(open).toContainText('From Alex Morgan');
  await expect(page.getByText(answer, { exact: true })).toHaveCount(0);
  await expect(page.getByText("I don't know this yet", { exact: false })).toHaveCount(0);
  await page.goto('/review');
  const card = page.locator('.review-card').filter({ hasText: 'Morgan Example:' });
  await card.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect
    .poll(
      async () =>
        (await snapshot(page)).review.find((r: { statement: string }) => r.statement === answer)
          ?.status,
    )
    .toBe('approved');
  await page.goto('/handover?role=president');
  await expect(page.getByText(answer, { exact: true })).toBeVisible();
});

test('a lost Send response is reconciled by a read with no duplicate Review proposals', async ({
  page,
}) => {
  await seed(page);
  await start(page, 'interview-lost-response');
  const before = await snapshot(page);
  await page.locator('.interview-question textarea').nth(0).fill(answer);
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Check saved status', exact: true })).toBeVisible();
  await expect(page.locator('.interview-question textarea').nth(0)).toHaveValue(answer);
  await expect(page.getByRole('button', { name: 'Try again', exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Check saved status', exact: true }).click();
  await expect(page.getByText('Follow-up round 2 of 3', { exact: false })).toBeVisible();
  const after = await snapshot(page);
  expect(after.review.length - before.review.length).toBe(1);
  expect(after.handover_interviews.president.received_submissions).toHaveLength(1);
});

test('failed extraction keeps answers and progress; explicit recovery can send the same batch', async ({
  page,
}) => {
  await seed(page);
  await start(page, 'interview-extraction-error');
  const before = await snapshot(page);
  await page.locator('.interview-question textarea').nth(0).fill(answer);
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('could not be sent for review');
  const failed = await snapshot(page);
  expect(failed.handover_interviews.president.round).toBe(1);
  expect(failed.review).toEqual(before.review);
  await page.goto('/handover/interview/president');
  await expect(page.locator('.interview-question textarea').nth(0)).toHaveValue(answer);
  await page.getByRole('button', { name: 'Check saved status', exact: true }).click();
  await page.getByRole('button', { name: 'Try again', exact: true }).click();
  await expect(page.getByText('Thanks. 1 answer sent.', { exact: true })).toBeVisible();
});

test('all blank answers can be skipped and remain open for the incoming officer', async ({
  page,
}) => {
  await seed(page);
  await start(page);
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'All done', exact: true })).toBeVisible();
  await expect(page.getByText('No answers were sent.', { exact: false })).toBeVisible();
  await page.getByRole('link', { name: 'Read the role reference', exact: true }).click();
  await expect(
    page.getByRole('region', { name: 'Still open from the handover' }).locator('li'),
  ).toHaveCount(5);
});

test('fallback cards are honest and preparing another set is explicit', async ({ page }) => {
  await seed(page);
  await page.goto('/settings/turnover?scenario=interview-fallback');
  await page.getByRole('button', { name: /Start handover for Alex Morgan, President/ }).click();
  await expect(
    page.getByText('Questions came from a simple check, not the full interview.', { exact: true }),
  ).toBeVisible();
  expect(await page.locator('.interview-question').count()).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Try again', exact: true }).click();
  await expect(page.locator('.interview-question')).toHaveCount(5);
});

test('source back navigation preserves the exact unsent draft and question context', async ({
  page,
}) => {
  await seed(page);
  await start(page);
  await page.locator('.interview-question textarea').first().fill(answer);
  await page.locator('.interview-sources .source-chip').first().click();
  await page.getByRole('link', { name: 'Back to handover', exact: true }).click();
  await expect(page).toHaveURL(/\/handover\/interview\/president$/);
  await expect(page.locator('.interview-question textarea').first()).toHaveValue(answer);
});

test('keyboard and screen-reader flow and phone width remain usable', async ({ page }) => {
  await seed(page);
  await start(page);
  const first = page.locator('.interview-question textarea').first();
  await first.focus();
  await page.keyboard.type('A keyboard answer.');
  await page.keyboard.press('Tab');
  await expect(page.locator('.interview-question textarea').nth(1)).toBeFocused();
  const scan = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
  expect(scan.violations).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Send answers', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('heading', { name: 'Handover: President', exact: true }),
  ).toBeFocused();
});

test('a cost stop leaves exact fallback questions answerable without adding an allowance', async ({
  page,
}) => {
  await seed(page);
  await page.goto('/settings/turnover?scenario=interview-cost-limit');
  await page.getByRole('button', { name: /Start handover for Alex Morgan, President/ }).click();
  await expect(page.getByText('The cost limit was reached.', { exact: false })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Try again', exact: true })).toHaveCount(0);
  const before = await snapshot(page);
  await page.locator('.interview-question textarea').first().fill(answer);
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'All done', exact: true })).toBeVisible();
  const after = await snapshot(page);
  expect(after.usage).toEqual(before.usage);
});

test('denied draft storage is explained and sending still uses the exact in-memory answer', async ({
  page,
}) => {
  await seed(page);
  await page.addInitScript(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key.includes('clubops-interview-draft-v1'))
        throw new DOMException('Synthetic quota', 'QuotaExceededError');
      return original.call(this, key, value);
    };
  });
  await start(page);
  await page.locator('.interview-question textarea').first().fill(answer);
  await expect(
    page.getByText('Draft could not be saved in this tab.', { exact: false }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Send answers', exact: true }).click();
  await expect(page.getByText('Thanks. 1 answer sent.', { exact: true })).toBeVisible();
  expect((await snapshot(page)).review.at(-1).statement).toBe(answer);
});

test('another officer can read questions without seeing an editable answer form', async ({
  page,
}, info) => {
  await seed(page);
  await start(page);
  await page.evaluate(() =>
    localStorage.setItem(
      'clubops.demo.session.v1',
      JSON.stringify({ club: 'running-club', role: 'events' }),
    ),
  );
  await page.reload();
  await expect(
    page.getByText('Only Alex Morgan can answer these questions.', { exact: true }),
  ).toBeVisible();
  await expect(page.locator('.interview-question.is-locked')).toHaveCount(5);
  await expect(page.locator('.interview-question textarea')).toHaveCount(0);
  await page.screenshot({
    path: `../output/c64-visual/${info.project.name}-locked.png`,
    fullPage: true,
  });
  await expect(page.getByRole('button', { name: 'Send answers', exact: true })).toHaveCount(0);
});

test('sent answers show as read-only cards that keep their line breaks', async ({ page }, info) => {
  await seed(page);
  await start(page);
  await page.evaluate((text) => {
    const key = 'clubops.demo.workspace.v1.running-club';
    const w = JSON.parse(localStorage.getItem(key)!);
    Object.assign(w.handover_interviews.president, {
      status: 'done',
      answered_count: 1,
      sent_answers: [{ question: 'Who do you rely on?', answer: text }],
    });
    localStorage.setItem(key, JSON.stringify(w));
  }, answer);
  await page.reload();
  const sent = page.getByRole('list', { name: 'Sent answers' });
  await expect(sent.locator('.interview-question.is-locked')).toHaveCount(1);
  await expect(sent.locator('textarea')).toHaveCount(0);
  await expect(sent.locator('.interview-answer')).toHaveText(answer, { useInnerText: true });
  await page.screenshot({
    path: `../output/c64-visual/${info.project.name}-sent.png`,
    fullPage: true,
  });
  const scan = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
  expect(scan.violations).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('a long question wraps completely on both screen sizes', async ({ page }) => {
  await seed(page);
  await start(page);
  const long = 'Question '.repeat(44).slice(0, 396) + 'end?';
  await page.evaluate((text) => {
    const key = 'clubops.demo.workspace.v1.running-club';
    const w = JSON.parse(localStorage.getItem(key)!);
    w.handover_interviews.president.questions[0].text = text;
    localStorage.setItem(key, JSON.stringify(w));
  }, long);
  await page.reload();
  await expect(page.locator('.interview-question h2').first()).toHaveText(long);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
