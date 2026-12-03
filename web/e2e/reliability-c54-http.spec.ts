/** Synthetic contract cases; never targets production. */
import { expect, test } from '@playwright/test';
import { fixture, start, receipt, description, nextQuestion } from './c54-fixture';
const ids = Array.from({ length: 20 }, (_, i) => `P${String(i + 1).padStart(2, '0')}`);
for (const id of ids)
  test(`${id} synthetic planner contract recovery`, async ({ page }, info) => {
    const { state, runId } = await fixture(page, id);
    try {
      switch (id) {
        case 'P01':
          await start(page);
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.starts).toBe(1);
          break;
        case 'P02':
          await page.goto('/events/new');
          await page.getByLabel('Describe your event').fill('Run');
          await expect(page.getByRole('button', { name: 'Plan it', exact: true })).toBeDisabled();
          expect(state.starts).toBe(0);
          break;
        case 'P03':
          await page.goto('/events/new');
          await page.getByLabel('Describe your event').fill(description);
          await page.getByRole('button', { name: 'Plan it', exact: true }).dblclick();
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.starts).toBe(1);
          break;
        case 'P04':
          await start(page);
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          await page.reload();
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.starts).toBe(1);
          expect(state.polls).toBeGreaterThanOrEqual(2);
          break;
        case 'P05':
          state.startFailure = true;
          await start(page);
          await expect(page.getByRole('alert')).toBeVisible();
          {
            const check = page.getByRole('link', { name: 'Check saved events', exact: true });
            if (await check.count()) await check.click();
            else await page.getByRole('button', { name: 'Try again', exact: true }).click();
            expect(state.starts, 'recovery must not submit another paid start').toBe(1);
            await expect(page).toHaveURL(/\/events$/);
          }
          break;
        case 'P06':
          state.malformed = true;
          await start(page);
          await expect(page.getByRole('alert')).toContainText(/incompatible|confirm/i);
          expect(state.starts).toBe(1);
          await expect(
            page.getByRole('link', { name: 'Check saved events', exact: true }),
          ).toBeVisible();
          break;
        case 'P07':
          state.status = 'running';
          state.pollFailure = false;
          await page.goto(`/events/new?run=${runId}`);
          await expect(
            page.getByRole('status').filter({ hasText: 'Working on your plan' }),
          ).toBeVisible();
          state.pollFailure = true;
          await expect(page.getByRole('alert')).toBeVisible({ timeout: 10000 });
          await expect(page.getByText('Plan status unavailable', { exact: false })).toBeVisible();
          state.pollFailure = false;
          state.status = 'waiting_for_user';
          await page.getByRole('button', { name: 'Try again', exact: true }).click();
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.starts).toBe(0);
          break;
        case 'P08':
        case 'P09':
          state.question =
            id === 'P08'
              ? 'Which synthetic detail should we confirm? '.repeat(12).slice(0, 400)
              : '🏃'.repeat(399) + '?';
          await page.goto(`/events/new?run=${runId}`);
          // Each question is shown on its own marked line (F-422), one question at a time (C-59); the wording
          // is all there across the questions.
          {
            const shown: string[] = [];
            const next = page.getByRole('button', { name: 'Next question', exact: true });
            await expect(page.locator('.agent-question .question-line').first()).toBeVisible();
            for (;;) {
              shown.push(
                ...(await page.locator('.agent-question .question-line').allTextContents()),
              );
              if (!(await next.count())) break;
              await next.click();
            }
            expect(shown.join(' ')).toBe(state.question.trim());
          }
          expect(
            await page
              .locator('.agent-question')
              .evaluate((el) => el.scrollWidth <= el.clientWidth),
          ).toBe(true);
          expect(
            await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
          ).toBe(true);
          break;
        case 'P10':
          state.question = 'Q'.repeat(401);
          await page.goto(`/events/new?run=${runId}`);
          await expect(page.getByRole('alert')).toContainText('incompatible data');
          expect(state.starts).toBe(0);
          await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toHaveCount(
            0,
          );
          break;
        case 'P11':
        case 'P12':
          state.answerFailure = true;
          await page.goto(`/events/new?run=${runId}`);
          await page.getByPlaceholder('Your answer').fill('At 16:00, synthetic answer.');
          await page.getByRole('button', { name: 'Answer and continue' }).click();
          await expect(page.getByPlaceholder('Your answer')).toHaveValue(
            'At 16:00, synthetic answer.',
          );
          await expect(page.getByRole('alert')).toBeVisible();
          expect(state.answers).toBe(1);
          if (id === 'P12') {
            await page.getByRole('button', { name: 'Check plan status', exact: true }).click();
            await expect(page.locator('.agent-question')).toContainText(nextQuestion);
            await expect(page.getByPlaceholder('Your answer')).toHaveValue('');
            expect(state.answers).toBe(1);
          }
          break;
        case 'P13':
        case 'P14':
          await page.goto(`/events/new?run=${runId}`);
          await page.getByPlaceholder('Your answer').fill('Indoors at noon, synthetic.');
          await page.getByRole('button', { name: 'Answer and continue' }).click();
          await expect(page.locator('.agent-question')).toContainText(state.question);
          await expect(page.getByPlaceholder('Your answer')).toHaveValue('');
          expect(state.answers).toBe(1);
          break;
        case 'P15':
          state.wrongId = true;
          await page.goto(`/events/new?run=${runId}`);
          await expect(page.getByRole('alert')).toContainText('incompatible data');
          expect(state.starts).toBe(0);
          break;
        case 'P16':
          state.status = 'at_limit';
          await page.goto(`/events/new?run=${runId}`);
          await expect(
            page.getByRole('button', { name: 'Continue planning', exact: true }),
          ).toBeVisible();
          expect(state.continues).toBe(0);
          await page.getByRole('button', { name: 'Continue planning', exact: true }).click();
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.continues).toBe(1);
          expect(state.starts).toBe(0);
          break;
        case 'P17':
          state.status = 'failed';
          await page.goto(`/events/new?run=${runId}`);
          await page.getByRole('button', { name: 'Try again', exact: true }).click();
          await expect(page.getByPlaceholder('Your answer')).toBeVisible();
          expect(state.continues).toBe(1);
          expect(state.starts).toBe(0);
          break;
        case 'P18':
          state.status = 'at_limit';
          state.continueFailure = true;
          await page.goto(`/events/new?run=${runId}`);
          await page.getByRole('button', { name: 'Continue planning', exact: true }).click();
          await expect(page.getByRole('alert')).toBeVisible();
          {
            const check = page.getByRole('button', { name: 'Check plan status', exact: true });
            if (await check.count()) {
              state.status = 'waiting_for_user';
              state.question = nextQuestion;
              await check.click();
              await expect(page.getByPlaceholder('Your answer')).toBeVisible();
            } else
              await page.getByRole('button', { name: 'Continue planning', exact: true }).click();
            expect(
              state.continues,
              'uncertain continuation must reconcile before another allowance',
            ).toBe(1);
          }
          break;
        case 'P19':
          await page.goto('/events/new');
          await page.getByLabel('Describe your event').fill(description);
          await page.reload();
          await expect(page.getByLabel('Describe your event')).toHaveValue(description);
          expect(state.starts).toBe(0);
          break;
        case 'P20':
          state.startFailure = true;
          await start(page);
          await expect(page.getByRole('alert')).toContainText(/permission|allowed/i);
          await expect(page.getByLabel('Describe your event')).toHaveValue(description);
          expect(state.starts).toBe(1);
          await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toHaveCount(
            0,
          );
          break;
      }
    } finally {
      await receipt(info, id, state);
    }
  });
