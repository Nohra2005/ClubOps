/** C-54 contract campaign: all API responses are synthetic; never targets production. */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';

const ids = Array.from({ length: 20 }, (_, i) => `P${String(i + 1).padStart(2, '0')}`);
const description =
  'Synthetic campus run on November 20 at Green Field, 30 AUB students, free, no expenses.';
const firstQuestion = 'What time should the synthetic event start?';
const nextQuestion = 'Which synthetic venue should we use?';

type State = {
  starts: number;
  answers: number;
  continues: number;
  polls: number;
  requests: Record<string, number>;
  statuses: number[];
  status: string;
  question: string;
  pollFailure: boolean;
  startFailure: boolean;
  malformed: boolean;
  answerFailure: boolean;
  continueFailure: boolean;
  wrongId: boolean;
};
async function fixture(page: Page, id: string) {
  const workspace = createWorkspace('running-club');
  const state: State = {
    starts: 0,
    answers: 0,
    continues: 0,
    polls: 0,
    requests: {},
    statuses: [],
    status: 'waiting_for_user',
    question: firstQuestion,
    pollFailure: false,
    startFailure: false,
    malformed: false,
    answerFailure: false,
    continueFailure: false,
    wrongId: false,
  };
  const runId = `run-c54-${id.toLowerCase()}`;
  const wire = () => ({
    run_id: state.wrongId ? 'run-other' : runId,
    club_id: 'running-club',
    event_id: null,
    status: state.status,
    steps_used: 1,
    step_limit: 60,
    cost_usd: '0.001',
    cost_limit_usd: '0.05',
    steps: [
      {
        n: 1,
        tool:
          state.status === 'failed'
            ? 'reach-model'
            : state.status === 'waiting_for_user'
              ? 'ask-user'
              : 'search-memory',
        text:
          state.status === 'waiting_for_user'
            ? state.question
            : state.status === 'failed'
              ? 'The AI service could not be reached.'
              : 'Reading the sourced rulebook.',
        state:
          state.status === 'waiting_for_user'
            ? 'question'
            : state.status === 'failed'
              ? 'failed'
              : 'done',
      },
    ],
  });
  await page.route('**/api/**', async (route) => {
    const req = route.request();
    const pathname = new URL(req.url()).pathname;
    if (!pathname.startsWith('/api/')) return route.fallback();
    const path = pathname.slice(4);
    const key = `${req.method()} ${path}`;
    state.requests[key] = (state.requests[key] || 0) + 1;
    const send = async (json: unknown, status = 200) => {
      state.statuses.push(status);
      await route.fulfill({ status, json });
    };
    if (path === '/me')
      return send({
        user: workspace.members[0],
        role: 'president',
        club: clubs[0],
        counts: { overdue_events: 0, review: 0, reminders: 0 },
      });
    if (path === '/events') return send(workspace.events);
    if (
      path === '/tasks/late' ||
      path === '/review' ||
      path === '/knowledge' ||
      path === '/inbox' ||
      path === '/inbox/skipped'
    )
      return send([]);
    if (path === '/cabinet') return send(workspace.members);
    if (path === '/calendar/connection' || path === '/inbox/gmail')
      return send({
        state: 'not_set_up',
        source: null,
        can_connect: false,
        can_manage: false,
        access_changes_waiting: 0,
      });
    if (path === '/events/plan') {
      state.starts++;
      if (id === 'P03') await new Promise((resolve) => setTimeout(resolve, 250));
      if (state.startFailure)
        return send({ detail: 'Synthetic response unavailable.' }, id === 'P20' ? 403 : 503);
      return send(state.malformed ? {} : { run_id: runId }, 202);
    }
    if (path === `/runs/${runId}`) {
      state.polls++;
      if (state.pollFailure && state.polls > 1)
        return send({ detail: 'Synthetic poll outage.' }, 503);
      return send(wire());
    }
    if (path === `/runs/${runId}/answer`) {
      state.answers++;
      if (id !== 'P11')
        state.question =
          id === 'P14'
            ? 'You previously said indoors. Is the synthetic venue now outdoors?'
            : nextQuestion;
      if (state.answerFailure) return send({ detail: 'Synthetic answer response lost.' }, 503);
      return send(wire());
    }
    if (path === `/runs/${runId}/continue`) {
      state.continues++;
      state.status = 'waiting_for_user';
      state.question = nextQuestion;
      if (state.continueFailure) {
        state.status = 'at_limit';
        return send({ detail: 'Synthetic continuation response lost.' }, 503);
      }
      return send(wire());
    }
    return send({ detail: 'Unscripted API path refused.' }, 501);
  });
  return { state, runId };
}
async function start(page: Page) {
  await page.goto('/events/new');
  await page.getByLabel('Describe your event').fill(description);
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
}
async function receipt(info: TestInfo, id: string, state: State) {
  await info.attach('c54-receipt', {
    contentType: 'application/json',
    body: JSON.stringify({
      case_id: id,
      layer: 'http_fixture',
      synthetic: true,
      provider_cost_usd: 0,
      model_tokens: null,
      scripted_run_meter_usd: 0.001,
      requests: state.requests,
      response_statuses: state.statuses,
      starts: state.starts,
      answers: state.answers,
      continues: state.continues,
      polls: state.polls,
      semantic_scoring: 'unavailable: scripted output',
      officer_accepted: null,
    }),
  });
}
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
          await expect(page.locator('.agent-question .field > span')).toHaveText(state.question);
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
