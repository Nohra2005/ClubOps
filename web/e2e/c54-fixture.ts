import type { Page, TestInfo } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';
export const description =
  'Synthetic campus run on November 20 at Green Field, 30 AUB students, free, no expenses.';
const firstQuestion = 'What time should the synthetic event start?';
export const nextQuestion = 'Which synthetic venue should we use?';

export type State = {
  starts: number;
  answers: number;
  /** The text of every answer request, in order (C-59). */
  answerTexts: string[];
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
export async function fixture(page: Page, id: string) {
  const workspace = createWorkspace('running-club');
  const state: State = {
    starts: 0,
    answers: 0,
    answerTexts: [],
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
      state.answerTexts.push(String(req.postDataJSON()?.text ?? ''));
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
export async function start(page: Page) {
  await page.goto('/events/new');
  await page.getByLabel('Describe your event').fill(description);
  await page.getByRole('button', { name: 'Plan it', exact: true }).click();
}
export async function receipt(info: TestInfo, id: string, state: State) {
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
