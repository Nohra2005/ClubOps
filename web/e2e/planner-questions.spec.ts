/** C-59 / F-581: a grouped planner question is shown once and answered one question at a time. Synthetic only. */
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { fixture, nextQuestion } from './c54-fixture';
import { NO_ANSWER } from '../src/components/questionLines';

// The grouped question from the C-59 report, word for word (synthetic event).
const reported =
  'What is the event’s title, and where will the run start and the breakfast be held? Is it for AUB students ' +
  'only or are outside guests welcome? About how many people do you expect, and is entry free? Do you need ' +
  'tables, chairs or tents, and what food besides the 40 free coffees will be served?';
const questions = [
  'What is the event’s title, and where will the run start and the breakfast be held?',
  'Is it for AUB students only or are outside guests welcome?',
  'About how many people do you expect, and is entry free?',
  'Do you need tables, chairs or tents, and what food besides the 40 free coffees will be served?',
];

const form = (page: Page) => page.getByRole('form', { name: 'Questions from the planner' });
const box = (page: Page) => page.getByPlaceholder('Your answer');
const next = (page: Page) => page.getByRole('button', { name: 'Next question', exact: true });
const back = (page: Page) => page.getByRole('button', { name: 'Back', exact: true });
const send = (page: Page) => page.getByRole('button', { name: 'Answer and continue', exact: true });
const noSideScroll = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);

async function open(page: Page, question: string) {
  const { state, runId } = await fixture(page, 'C59');
  state.question = question;
  await page.goto(`/events/new?run=${runId}`);
  await expect(box(page)).toBeVisible();
  return state;
}

test('a past event date asks for a new date before starting a run', async ({ page }) => {
  // It is already 5 December in Beirut.
  await page.clock.setFixedTime(new Date('2026-12-04T22:30:00Z'));
  const { state } = await fixture(page, 'C77');
  await page.goto('/events/new');
  const description = page.getByLabel('Describe your event');
  const plan = page.getByRole('button', { name: 'Plan it', exact: true });
  await description.fill('A synthetic club workshop on Dec 1.');
  await plan.click();
  await expect(page.getByRole('alert')).toContainText(
    '1 Dec was 4 days ago. What future date should we use instead?',
  );
  expect(state.starts).toBe(0);

  await description.fill('A synthetic club workshop on Dec 5 at 00:15.');
  await plan.click();
  await expect(page.getByRole('alert')).toContainText('00:15 Beirut time has already passed');
  expect(state.starts).toBe(0);

  await description.fill('A synthetic club workshop on Dec 5 at 01:00.');
  await plan.click();
  await expect(box(page)).toBeVisible();
  expect(state.starts).toBe(1);
});

test('a past date answer stays editable and is replaced before the group is sent', async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date('2026-12-05T08:00:00Z'));
  const state = await open(
    page,
    'What date will the event start? Where will the event take place?',
  );
  await box(page).fill('December 1');
  await next(page).click();
  await expect(page.getByRole('alert')).toContainText('What future date should we use instead?');
  await expect(box(page)).toHaveValue('December 1');
  expect(state.answers).toBe(0);

  await box(page).fill('December 6');
  await next(page).click();
  await box(page).fill('The synthetic workshop room');
  await send(page).click();
  await expect(page.locator('.agent-question')).toContainText(nextQuestion);
  expect(state.answerTexts).toEqual(['1. December 6\n2. The synthetic workshop room']);
});

test('the current question is shown once, as plain steps and not as an error', async ({ page }) => {
  await open(page, reported);
  // Once on the page: in the form, not repeated in the step list above it.
  await expect(page.getByText(questions[0], { exact: true })).toHaveCount(1);
  await expect(form(page).getByText(questions[0], { exact: true })).toBeVisible();
  await expect(page.locator('.agent-steps')).toContainText(
    'Asked you 4 questions. Answer them below.',
  );
  await expect(page.locator('.agent-steps')).not.toContainText(questions[0]);
  await expect(page.locator('.step-question')).not.toHaveCSS('color', 'rgb(179, 72, 60)');
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText('❓');
  await expect(form(page).getByText('Question 1 of 4')).toBeVisible();
  // The answer box is named by its question.
  await expect(page.getByRole('textbox', { name: questions[0] })).toBeVisible();
  const results = await new AxeBuilder({ page })
    .include('.agent-panel')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(results.violations.map((v) => v.id)).toEqual([]);
});

test('each question gets its own box and every answer is sent once, in order', async ({ page }) => {
  const state = await open(page, reported);
  await box(page).fill('Synthetic Sunrise Run; start at Green Field, breakfast at the Oval');
  await next(page).click();
  await expect(form(page).getByText(questions[1], { exact: true })).toBeVisible();
  await expect(box(page)).toBeFocused();
  await expect(box(page)).toHaveValue('');
  await back(page).click();
  // Going back keeps what was typed.
  await expect(box(page)).toHaveValue(
    'Synthetic Sunrise Run; start at Green Field, breakfast at the Oval',
  );
  await next(page).click();
  await box(page).fill('Outside guests welcome');
  await next(page).click();
  // The third is left empty on purpose.
  await next(page).click();
  await expect(form(page).getByText(questions[3], { exact: true })).toBeVisible();
  await expect(form(page)).toContainText('2 answered');
  await expect(next(page)).toHaveCount(0);
  await box(page).fill('Two tables, no tents.\nFruit and water.');
  await send(page).click();
  await expect(page.locator('.agent-question')).toContainText(nextQuestion);
  expect(state.answers).toBe(1);
  expect(state.answerTexts).toEqual([
    [
      '1. Synthetic Sunrise Run; start at Green Field, breakfast at the Oval',
      '2. Outside guests welcome',
      `3. ${NO_ANSWER}`,
      '4. Two tables, no tents.\nFruit and water.',
    ].join('\n'),
  ]);
  // The next question starts empty, as a single box.
  await expect(box(page)).toHaveValue('');
  await expect(page.getByText('Question 1 of')).toHaveCount(0);
});

test('a refused send keeps every answer and a retry sends the same text', async ({ page }) => {
  const state = await open(page, reported);
  let refusals = 0;
  // A definite refusal (nothing was saved), so the same answer may be sent again.
  await page.route('**/api/runs/*/answer', async (route) => {
    if (refusals++) return route.fallback();
    state.answerTexts.push(String(route.request().postDataJSON()?.text ?? ''));
    await route.fulfill({ status: 422, json: { detail: 'Synthetic refusal.' } });
  });
  const typed = ['Synthetic Trail Run, Green Field', 'AUB students only', '40, free', 'No'];
  for (const [i, text] of typed.entries()) {
    await box(page).fill(text);
    if (i < typed.length - 1) await next(page).click();
  }
  await send(page).click();
  await expect(page.getByRole('alert')).toContainText('Your edits are still on this page.');
  // The question did not change, so nothing typed is lost.
  await expect(box(page)).toHaveValue('No');
  for (const text of typed.slice(0, -1).reverse()) {
    await back(page).click();
    await expect(box(page)).toHaveValue(text);
  }
  for (let i = 0; i < 3; i++) await next(page).click();
  await send(page).click();
  await expect(page.locator('.agent-question')).toContainText(nextQuestion);
  expect(state.answerTexts).toHaveLength(2);
  expect(state.answerTexts[1]).toBe(state.answerTexts[0]);
  expect(state.answerTexts[1]).toBe(typed.map((text, i) => `${i + 1}. ${text}`).join('\n'));
});

test('an unconfirmed send is checked before anything is sent again', async ({ page }) => {
  const state = await open(page, reported);
  state.answerFailure = true;
  for (let i = 0; i < 3; i++) await next(page).click();
  await box(page).fill('No tents');
  await send(page).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(send(page)).toBeDisabled();
  await page.getByRole('button', { name: 'Check plan status', exact: true }).click();
  await expect(page.locator('.agent-question')).toContainText(nextQuestion);
  expect(state.answers).toBe(1);
  expect(state.answerTexts[0]).toContain(`1. ${NO_ANSWER}`);
  expect(state.answerTexts[0]).toContain('4. No tents');
});

test('a long grouped question stays readable on any width', async ({ page }) => {
  const long = 'Which synthetic detail should we confirm? '.repeat(12).slice(0, 400);
  await open(page, long);
  const shown: string[] = [];
  for (;;) {
    shown.push((await form(page).locator('.question-text').innerText()).replace(/\s+/g, ' '));
    expect(await noSideScroll(page)).toBe(true);
    if (!(await next(page).count())) break;
    await next(page).click();
  }
  // Every character of the question is shown, across the questions.
  expect(shown.join(' ')).toBe(long.trim());
  await expect(form(page).getByText(`Question ${shown.length} of ${shown.length}`)).toBeVisible();
});

test('a single long unbroken question wraps inside the form', async ({ page }) => {
  const long = '🏃'.repeat(399) + '?';
  await open(page, long);
  const panel = page.locator('.agent-question');
  expect(await panel.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
  expect(await noSideScroll(page)).toBe(true);
  await expect(send(page)).toBeVisible();
});

test('many tiny questions still leave an answerable form', async ({ page }) => {
  const state = await open(page, 'X? '.repeat(60).trim());
  await expect(next(page)).toHaveCount(0);
  await box(page).fill('Please clarify which details matter first.');
  await send(page).click();
  await expect(page.locator('.agent-question')).toContainText(nextQuestion);
  expect(state.answerTexts).toEqual(['Please clarify which details matter first.']);
});

test('pending answers are read-only and a new identical question starts empty', async ({
  page,
}) => {
  const question = 'What time does the synthetic event begin?';
  await open(page, question);
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/runs/*/answer', async (route) => {
    const runId = new URL(route.request().url()).pathname.split('/')[3];
    await gate;
    await route.fulfill({
      json: {
        run_id: runId,
        club_id: 'running-club',
        event_id: null,
        status: 'waiting_for_user',
        steps_used: 2,
        step_limit: 60,
        cost_usd: '0.002',
        cost_limit_usd: '0.05',
        steps: [
          { n: 1, tool: 'ask-user', text: `Q: ${question} A: 9am`, state: 'done' },
          { n: 2, tool: 'ask-user', text: question, state: 'question' },
        ],
      },
    });
  });
  await box(page).fill('9am');
  await send(page).click();
  await expect(box(page)).toHaveAttribute('readonly', '');
  release();
  await expect(box(page)).not.toHaveAttribute('readonly', '');
  await expect(box(page)).toHaveValue('');
});
