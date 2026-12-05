import { applyTurnover, initialTurnover, type TurnoverAction, localDate } from '../turnover/model';
import { ApiError, type RequestOptions, type Transport } from './client';
import { isShared } from './review-policy';
import { answerFromEvent } from '../chat/conversations';
import { formatDate } from '../lib';
import type { RoleDirectory } from '../roles/model';
import { isInterviewRole, type InterviewSubmission } from '../handover/interview';
import { sampleInterview, submitSampleInterview } from '../handover/mockInterview';
import {
  clubs,
  createWorkspace,
  DEMO_TODAY,
  eventFor,
  demoTimestamp,
  proposalFor,
} from './fixtures';
import {
  draftLabels,
  roleLabels,
  type AgentRun,
  type CalendarItem,
  type ChatReply,
  type ChatThread,
  type Draft,
  type DraftType,
  type EventDetail,
  type EventFields,
  type KnowledgeItem,
  type Me,
  type ReviewCard,
  type Role,
  type Workspace,
  unfilledFields,
} from './types';

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}
export const sessionKey = 'clubops.demo.session.v1';
export const workspaceKey = (club: string) => `clubops.demo.workspace.v1.${club}`;
export interface DemoSession {
  club: string;
  role: Role;
}
export function readSession(storage: StorageLike): DemoSession {
  try {
    const value = JSON.parse(storage.getItem(sessionKey) ?? '{}');
    if (clubs.some((c) => c.id === value.club) && Object.keys(roleLabels).includes(value.role))
      return value;
  } catch {
    /* A damaged preview session resets safely. */
  }
  return { club: 'running-club', role: 'president' };
}
const id = (prefix: string) => `${prefix}-${crypto.randomUUID()}`;
const now = () => new Date().toISOString();
const clone = <T>(value: T): T => structuredClone(value);
const requiredText = (value: unknown, max = 20_000): string => {
  if (typeof value !== 'string' || !value.trim() || value.length > max)
    throw new ApiError('Please enter some text before continuing.', 422);
  return value.trim();
};
/** The demo club's roles: the five every club has, plus one for each other label a member holds. */
function demoRoles(members: Workspace['members']): RoleDirectory {
  const base: [Role, string][] = [
    ['president', 'President'],
    ['vice_president', 'Vice President'],
    ['treasurer', 'Treasurer'],
    ['secretary', 'Secretary'],
    ['communications', 'Social Media'],
  ];
  const custom = members
    .map((member) => member.role)
    .filter((role) => role !== 'adviser' && !base.some(([label]) => label === role));
  const all: [Role, string, boolean][] = [
    ...base.map(([label, name]): [Role, string, boolean] => [label, name, true]),
    ...[...new Set(custom)].map((label): [Role, string, boolean] => [
      label,
      roleLabels[label],
      false,
    ]),
  ];
  return {
    roles: all.map(([label, name, isBase]) => ({
      key: label,
      name,
      task_label: label,
      features: [],
      base: isBase,
      editable: !isBase,
      holders: members.filter((member) => member.role === label).length,
    })),
    features: [],
    task_labels: [],
  };
}
function requireClubRole(members: Workspace['members'], role: Role) {
  if (!demoRoles(members).roles.some((r) => r.task_label === role))
    throw new ApiError('Choose a role defined for this club.', 422);
}
const setupQuestions = [
  "What is your club or society's official name?",
  'Are you a club or a faculty society? If a society, which faculty?',
  'Who is your club adviser (name and AUB e-mail), and which department or office supports your club?',
  'The standard OSA cabinet roles are already known. Do you have a sub-cabinet or committees beyond them? Which roles, and who holds each (name, e-mail, phone)?',
  'What are your signature events and activities?',
  'Which venues do you usually use, and for what?',
  'Which organizations sponsor or partner with your club, and who is your contact there (name and e-mail)?',
  'What recurring dates or seasonal activities should the next cabinet know about?',
  'Which communication channels do you use? Do not paste passwords or private links.',
  'What practical lesson should the next cabinet carry forward?',
];

/** Friendly replies for greetings and small talk; anything about the club still needs a record. */
/** The one event whose title words a question uses most (at least one word of 3+ letters), if unambiguous. */
function eventNamedIn<T extends { title: string }>(events: T[], question: string): T | undefined {
  const words = new Set(question.toLowerCase().match(/[a-z0-9]{3,}/g) ?? []);
  const scored = events
    .map((event) => ({
      event,
      score: (event.title.toLowerCase().match(/[a-z0-9]{3,}/g) ?? []).filter((w) => words.has(w))
        .length,
    }))
    .filter((row) => row.score > 0)
    .sort((a, b) => b.score - a.score);
  if (!scored.length || scored[1]?.score === scored[0].score) return undefined;
  return scored[0].event;
}

function smallTalk(text: string, firstName: string): ChatReply | undefined {
  const t = text
    .trim()
    .toLowerCase()
    .replace(/[!.?\s]+$/, '');
  const chat = (reply: string): ChatReply => ({
    kind: 'chat',
    known: false,
    text: reply,
    basis: 'none',
    citations: [],
  });
  if (
    /^(hi+|hey+|hello+|hola|yo|salam|marhaba|good (morning|afternoon|evening))( there| clubops)?$/.test(
      t,
    ) ||
    t.length < 3
  )
    return chat(`Hi ${firstName}! What would you like to know about your club today?`);
  if (/^how are you( doing)?( today)?$/.test(t))
    return chat(`I'm doing well, thanks for asking, ${firstName}. What can I help you with?`);
  if (/^(thanks|thank you|thx|ty|cheers)( a lot| so much)?$/.test(t))
    return chat("You're welcome! Ask me anything else about the club whenever you like.");
  if (/^(bye|goodbye|see you|good night)( later)?$/.test(t))
    return chat(`Bye ${firstName}! Come back any time.`);
  if (/^(who are you|what can you do|what do you do|help)$/.test(t))
    return chat(
      "I'm ClubOps. I can answer questions from your club's approved records, help you plan events, and take notes you want the club to remember. What would you like to do?",
    );
}

export function createMockTransport(
  storage: StorageLike,
  session: DemoSession,
  options: { delay?: number; scenario?: string } = {},
): Transport {
  const club = clubs.find((c) => c.id === session.club) ?? clubs[0];
  const load = (): Workspace => {
    try {
      const stored = JSON.parse(storage.getItem(workspaceKey(club.id)) ?? 'null');
      if (
        stored &&
        Array.isArray(stored.events) &&
        Array.isArray(stored.review) &&
        stored.runs &&
        stored.usage
      )
        return stored;
    } catch {
      /* Only synthetic demo data is re-seeded. */
    }
    return createWorkspace(club.id);
  };
  const save = (data: Workspace) => storage.setItem(workspaceKey(club.id), JSON.stringify(data));
  const mutateAllowed = (presidentOnly = false) => {
    if (session.role === 'adviser' || (presidentOnly && session.role !== 'president'))
      throw new ApiError("You don't have permission for this action.", 403);
  };
  const charge = (data: Workspace, feature: string, amount = 0.006) => {
    data.usage.calls += 1;
    data.usage.cost_usd = Number((data.usage.cost_usd + amount).toFixed(3));
    const row = data.usage.by_feature.find((r) => r.name === feature);
    if (row) {
      row.calls++;
      row.cost_usd = Number((row.cost_usd + amount).toFixed(3));
    } else data.usage.by_feature.push({ name: feature, calls: 1, cost_usd: amount });
    data.usage.most_expensive_feature =
      [...data.usage.by_feature].sort((a, b) => b.cost_usd - a.cost_usd)[0]?.name ?? 'None yet';
  };
  // Saved conversations belong to one member of one club, like the real server's store.
  const threadsKey = `clubops.demo.chat.threads.v1.${club.id}.${session.role}`;
  const loadThreads = (): ChatThread[] => {
    try {
      const stored: unknown = JSON.parse(storage.getItem(threadsKey) ?? '[]');
      return Array.isArray(stored) ? (stored as ChatThread[]) : [];
    } catch {
      return [];
    }
  };
  const saveThreads = (store: ChatThread[], thread: ChatThread) => {
    thread.updated_at = new Date().toISOString();
    storage.setItem(
      threadsKey,
      JSON.stringify([...store.filter((t) => t.id !== thread.id), thread]),
    );
  };
  const findThread = (store: ChatThread[], threadId: string) => {
    const found = store.find((t) => t.id === threadId);
    if (!found) throw new ApiError('This conversation could not be found.', 404);
    return found;
  };
  const threadFor = (
    store: ChatThread[],
    threadId: unknown,
    eventId: unknown,
    text: string,
    data: Workspace,
  ): ChatThread => {
    if (typeof threadId === 'string' && threadId) return findThread(store, threadId);
    const space = typeof eventId === 'string' && eventId ? eventId : null;
    if (space && !data.events.some((e) => e.event_id === space))
      throw new ApiError('This event could not be found in your club.', 404);
    return {
      id: id('thread'),
      title: text.length > 80 ? `${text.slice(0, 79)}…` : text,
      event_id: space,
      updated_at: new Date().toISOString(),
      messages: [],
    };
  };
  const findEvent = (data: Workspace, eventId: string) => {
    const event = data.events.find((e) => e.event_id === eventId);
    if (!event) throw new ApiError('This event could not be found in your club.', 404);
    return event;
  };
  const addFact = (data: Workspace, text: string, group = 'A cabinet note'): ReviewCard => {
    const card: ReviewCard = {
      id: id('review'),
      type: 'fact',
      title: text.slice(0, 70),
      statement: text,
      source: { item_id: id('kh-note'), label: group, quote: text, kind: 'note' },
      group,
      kind: 'lesson',
      status: 'pending',
    };
    data.review.push(card);
    return card;
  };
  const newRun = (data: Workspace, event: EventDetail, phase = 'details') => {
    const run: AgentRun & { phase: string; polls: number } = {
      run_id: id('run'),
      event_id: event.event_id,
      status: phase === 'details' ? 'waiting_for_user' : 'working',
      phase,
      polls: 0,
      details: clone(event.fields),
      origins: clone(event.origins),
      steps_used: 1,
      step_limit: 8,
      cost_usd: 0.006,
      steps: [{ n: 1, text: 'Read your event description', state: 'done' }],
      ...(phase === 'details'
        ? {
            question: {
              kind: 'details' as const,
              text: 'Check the details before I build the plan.',
            },
          }
        : {}),
      fallback: options.scenario === 'fallback',
    };
    data.runs[run.run_id] = run;
    return run;
  };
  const eventFromBody = (data: Workspace, body: Record<string, unknown>) =>
    findEvent(data, String(body.event_id));

  return async (rawPath: string, request: RequestOptions = {}) => {
    const delay = options.scenario === 'loading' ? 1800 : (options.delay ?? 180);
    if (request.signal?.aborted) throw new DOMException('Cancelled', 'AbortError');
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => {
        request.signal?.removeEventListener('abort', abort);
        resolve();
      }, delay);
      const abort = () => {
        clearTimeout(timer);
        reject(new DOMException('Cancelled', 'AbortError'));
      };
      request.signal?.addEventListener('abort', abort, { once: true });
    });
    const url = new URL(rawPath, 'https://demo.invalid');
    const path = decodeURIComponent(url.pathname);
    const method = request.method ?? 'GET';
    const body = (request.body ?? {}) as Record<string, unknown>;
    const data = load();
    if (options.scenario === 'offline' && path !== '/me')
      throw new ApiError("Can't reach ClubOps. Your edits are kept on this page.");
    if (method !== 'GET') mutateAllowed();
    const paid =
      method === 'POST' &&
      (/^\/events\/(plan|[^/]+\/(rebuild|answers|drafts\/[^/]+|after-event))$/.test(path) ||
        path.startsWith('/chat/') ||
        /^\/runs\/.+\/answer$/.test(path) ||
        (path === '/setup/next' &&
          body.answer !== undefined &&
          body.answer !== '[skip]' &&
          !data.setup_complete));
    if (paid && options.scenario === 'ai-error')
      throw new ApiError("ClubOps couldn't finish this. Nothing was saved or sent.", 503);
    let result: unknown;

    if (path.startsWith('/__ui/handover-interviews')) {
      const actor = data.members.find((member) => member.role === session.role);
      if (!actor) throw new ApiError('This demo role has no cabinet member.', 403);
      const interviews = (data.handover_interviews ??= {});
      const part = path.split('/')[3];
      if (!part && method === 'GET') result = Object.values(interviews);
      else if (part === 'start' && method === 'POST') {
        mutateAllowed(true);
        const role = body.role;
        if (!isInterviewRole(role)) throw new ApiError('Choose an outgoing cabinet role.', 422);
        const outgoing = data.members.find(
          (m) => m.member_id === body.member_id && m.role === role,
        );
        if (!outgoing)
          throw new ApiError('This officer is no longer on the outgoing cabinet.', 409);
        const term = data.turnover?.draft?.id;
        if (!term) throw new ApiError('Save the next term before starting a handover.', 409);
        let interview = interviews[role];
        if (!interview || (interview.status === 'done' && interview.term_id !== term)) {
          const preparation =
            options.scenario === 'interview-fallback'
              ? 'fallback'
              : options.scenario === 'interview-cost-limit'
                ? 'cost_limit'
                : 'full';
          if (
            preparation !== 'full' &&
            !data.knowledge.some((k) => k.item_id === 'kh-demo-unchecked-club-note')
          )
            data.knowledge.push({
              item_id: 'kh-demo-unchecked-club-note',
              title: 'The club equipment cupboard',
              statement: 'Synthetic club equipment note: confirm who holds the cupboard key.',
              tab: 'tips',
              kind: 'procedure',
              scope: 'club',
              status: 'current',
              last_checked: '2024-01-01',
              sources: [],
              history: [],
              used_in: [],
            });
          interview = sampleInterview(club.id, term, role, outgoing, data.knowledge, preparation);
          interviews[role] = interview;
        } else if (
          body.retry &&
          interview.preparation === 'fallback' &&
          interview.answered_count === 0
        ) {
          const refreshed = sampleInterview(club.id, term, role, outgoing, data.knowledge);
          interviews[role] = interview = {
            ...refreshed,
            id: interview.id,
            revision: interview.revision + 1,
          };
        }
        result = interview;
      } else {
        if (!isInterviewRole(part)) throw new ApiError('Unknown handover role.', 404);
        const interview = interviews[part];
        if (path.endsWith('/answers') && method === 'POST') {
          if (!interview) throw new ApiError('This handover has not started.', 404);
          if (options.scenario === 'interview-extraction-error')
            throw new ApiError(
              'Your answers could not be sent for review. They are kept here. Please try again.',
              503,
            );
          const submitted = submitSampleInterview(
            interview,
            body as unknown as InterviewSubmission,
            actor,
          );
          interviews[part] = submitted.interview;
          for (const statement of submitted.statements) {
            const card = addFact(data, statement, `Handover: ${roleLabels[part]} · ${actor.name}`);
            card.source.kind = 'interview';
          }
          result = submitted.interview;
          if (options.scenario === 'interview-lost-response') {
            save(data);
            throw new ApiError(
              'Sending was not confirmed. Check saved status before trying again.',
              503,
            );
          }
        } else if (method === 'GET') result = interview ?? null;
        else throw new ApiError('Choose a valid handover action.', 422);
      }
    } else if (path === '/__ui/turnover') {
      const actor = data.members.find((member) => member.role === session.role);
      if (!actor) throw new ApiError('This demo role has no cabinet member.', 403);
      if (method === 'GET') {
        mutateAllowed(true);
        result = data.turnover ?? initialTurnover();
      } else {
        const next = applyTurnover(
          data.turnover ?? initialTurnover(),
          data.members,
          actor,
          body as unknown as TurnoverAction,
          localDate(),
          JSON.stringify([data.events, data.review, data.knowledge, data.members]),
        );
        data.turnover = next.state;
        data.members = next.members;
        result = next.state;
      }
    } else if (path === '/me') {
      const user = data.members.find((m) => m.role === session.role) ?? {
        member_id: `m-demo-${session.role}`,
        name: 'Taylor Quinn',
        email: 'taylor@example.com',
        role: session.role,
      };
      result = {
        user,
        role: session.role,
        club: { ...club, setup_complete: data.setup_complete },
        counts: {
          overdue_events: data.events.filter(
            (e) => e.overdue_tasks > 0 && !['done', 'closed', 'cancelled'].includes(e.status),
          ).length,
          review: data.review.filter((r) =>
            ['pending', 'waiting_second_president'].includes(r.status),
          ).length,
          reminders: data.events
            .flatMap((e) => e.tasks)
            .filter((t) => t.state === 'overdue' || t.state === 'due_today').length,
        },
        ...(data.turnover?.active &&
        data.turnover.active.members.some((member) => member.member_id === user.member_id)
          ? {
              demo_term: {
                id: data.turnover.active.id,
                label: data.turnover.active.label,
                start_date: data.turnover.active.start_date,
                end_date: data.turnover.active.end_date,
                acknowledged: data.turnover.active.acknowledged.includes(user.member_id),
              },
            }
          : {}),
        demo: true,
      } satisfies Me;
    } else if (path === '/tasks/late' && method === 'GET') {
      const today = new Date().toISOString().slice(0, 10);
      result = data.events
        .filter((e) => e.status !== 'cancelled')
        .flatMap((e) =>
          e.tasks
            .filter((t) => t.state === 'overdue')
            .map((t) => ({
              task_id: t.task_id,
              event_id: e.event_id,
              event: e.title,
              title: t.title,
              owner_role: t.owner_role,
              due: t.due,
              days_late: Math.max(
                1,
                Math.round((Date.parse(today) - Date.parse(t.due)) / 86400000),
              ),
            })),
        )
        .sort((a, b) => b.days_late - a.days_late);
    } else if (path === '/events' && method === 'GET') {
      result =
        options.scenario === 'empty'
          ? []
          : data.events.map(
              ({
                event_id,
                title,
                start,
                end,
                venue,
                status,
                task_count,
                tasks_done,
                overdue_tasks,
                event_type,
                plan_outdated,
              }) => ({
                event_id,
                title,
                start,
                end,
                venue,
                status,
                task_count,
                tasks_done,
                overdue_tasks,
                event_type,
                plan_outdated,
              }),
            );
    } else if (path === '/events/plan' && method === 'POST') {
      const description = requiredText(body.description);
      const event = eventFor(
        id('ev'),
        description.split(/[.!\n]/)[0].slice(0, 80),
        '2026-11-05',
        'draft',
        club.name,
      );
      event.fields = { ...event.fields, description, has_prizes: '', sponsors: '', budget: '' };
      event.origins = Object.fromEntries(
        Object.keys(event.fields).map((k) => [
          k,
          {
            origin: ['title', 'description'].includes(k)
              ? 'stated'
              : !event.fields[k as keyof EventFields]
                ? 'missing'
                : 'inferred',
          },
        ]),
      );
      event.agent_run = undefined;
      data.events.unshift(event);
      charge(data, 'Event planning');
      result = { run_id: newRun(data, event).run_id };
    } else if (/^\/runs\/[^/]+$/.test(path) && method === 'GET') {
      const run = data.runs[path.split('/')[2]];
      if (!run) throw new ApiError('This plan could not be found. Start a new plan.', 404);
      if (run.status === 'working') {
        run.polls = (run.polls ?? 0) + 1;
        const event = findEvent(data, run.event_id!);
        run.steps = [
          { n: 1, text: 'Checked the confirmed details', state: 'done' },
          { n: 2, text: 'Looked for relevant club knowledge', state: 'done' },
          { n: 3, text: 'Checking the demo requirements', state: 'running' },
        ];
        run.steps_used = 3;
        if (run.polls >= 2 && options.scenario === 'limit' && run.phase !== 'resumed') {
          run.status = 'limit_reached';
          run.steps_used = 8;
          run.cost_usd = 0.05;
          run.steps.push({
            n: 8,
            text: 'Stopped at the run limit; proposal not done',
            state: 'not_done',
          });
        } else if (run.polls >= 2 && !event.fields.has_prizes) {
          run.status = 'waiting_for_user';
          run.question = { text: 'Will there be prizes?', kind: 'text' };
          run.steps.push({ n: 4, text: 'Will there be prizes?', state: 'question' });
        } else if (run.polls >= 2) {
          run.status = 'done';
          delete run.question;
          run.steps[2].state = 'done';
          run.steps.push({ n: 4, text: 'Prepared the tasks and proposal draft', state: 'done' });
          run.steps_used = 4;
          run.cost_usd = 0.018;
          event.status = 'planned';
          event.plan_outdated = false;
          event.proposal = proposalFor(event.fields, club.name);
          event.agent_run = clone(run);
        }
      }
      result = run;
    } else if (/^\/runs\/[^/]+\/answer$/.test(path) && method === 'POST') {
      const run = data.runs[path.split('/')[2]];
      if (!run || run.status !== 'waiting_for_user')
        throw new ApiError('This run is not waiting for an answer.', 409);
      const text = requiredText(body.text);
      const event = findEvent(data, run.event_id!);
      if (run.question?.kind === 'details') {
        let fields: EventFields;
        try {
          fields = JSON.parse(text);
        } catch {
          throw new ApiError('Please check the event details and try again.', 422);
        }
        for (const key of [
          'title',
          'date',
          'time',
          'end_time',
          'venue',
          'audience',
          'expected_attendance',
          'budget',
        ] as const)
          requiredText(fields[key], 500);
        if (fields.date < '2026-11-05')
          run.infeasible = {
            name: 'Demo venue confirmation',
            lead_time_days: 14,
            earliest_date: '2026-11-05',
          };
        event.fields = fields;
        event.title = fields.title;
        event.venue = fields.venue;
        event.start = demoTimestamp(fields.date, fields.time);
        event.end = demoTimestamp(fields.date, fields.end_time);
        event.origins = Object.fromEntries(
          Object.keys(fields).map((k) => [
            k,
            { origin: fields[k as keyof EventFields] ? 'stated' : 'missing' },
          ]),
        );
      } else {
        // stored as the box's own choice, as the server does (F-643), so the box shows the answer (F-645)
        const said = text.trim().toLowerCase();
        event.fields.has_prizes = ['yes', 'no'].includes(said) ? said : '';
      }
      run.status = 'working';
      run.phase = 'planning';
      run.polls = 0;
      delete run.question;
      charge(data, 'Event planning');
      result = run;
    } else if (/^\/events\/[^/]+\/(rebuild|answers)$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      charge(data, 'Event planning');
      result = { run_id: newRun(data, event, 'planning').run_id };
    } else if (/^\/events\/[^/]+\/cancel$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      if (event.status === 'done' || event.status === 'closed')
        throw new ApiError("This event already happened, so it can't be cancelled.", 409);
      event.status = 'cancelled';
      data.review = data.review.filter((r) => r.type !== 'plan' || r.event_id !== event.event_id);
      result = event;
    } else if (/^\/events\/[^/]+$/.test(path) && method === 'DELETE') {
      const event = findEvent(data, path.split('/')[2]);
      if (['approved', 'done', 'closed'].includes(event.status))
        throw new ApiError('Cancel this event first. Finished events are kept as history.', 409);
      data.events = data.events.filter((e) => e.event_id !== event.event_id);
    } else if (/^\/events\/[^/]+\/approve-plan$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      if (
        event.plan_outdated ||
        event.revision !== body.revision ||
        event.status !== 'planned' ||
        (event.plan_sha256 && body.plan_sha256 !== event.plan_sha256)
      )
        throw new ApiError('This plan changed. Rebuild and review it before approving.', 409);
      if (unfilledFields(event.fields).length)
        throw new ApiError('Fill every event detail before approving.', 422);
      event.status = 'approved';
      event.approved_at = now();
      event.approved_by = data.members.find((m) => m.role === session.role)?.member_id ?? '';
      data.review = data.review.filter((r) => r.type !== 'plan' || r.event_id !== event.event_id);
      result = event;
    } else if (/^\/events\/[^/]+\/drafts\/[^/]+$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      const type = path.split('/')[4] as DraftType;
      if (!(type in draftLabels)) throw new ApiError('Unknown draft type.', 404);
      const text =
        type === 'sponsor_email'
          ? `Hello,\n\nOur club is planning ${event.title} on ${event.fields.date}. We would love to discuss supporting this event.\n\nWould you be available to talk?\n\nThank you,\nThe ${club.name} cabinet`
          : type === 'expense'
            ? `Expense draft · ${event.title}\nEstimated budget: ${event.fields.budget || 'to confirm'} USD\nItems and totals: add verified amounts before submitting.\nThis text does not replace the official Expense Form.`
            : `${event.title}\n${event.fields.date} · ${event.fields.time}\n${event.venue}\n\n${event.fields.description}\n\n${body.instruction ? `Requested change: ${String(body.instruction).slice(0, 500)}` : 'Check all details before sharing.'}`;
      const tone = body.tone === 'casual' || body.tone === 'formal' ? body.tone : 'usual';
      const draft: Draft = {
        type,
        text: tone === 'casual' ? `${text} 🏃` : text,
        tone,
        updated_at: now(),
        ...(type === 'sponsor_email'
          ? { recipient: 'sponsor@example.com', subject: `${event.title} · partnership enquiry` }
          : {}),
      };
      event.drafts[type] = draft;
      charge(data, 'Drafts');
      result = draft;
    } else if (/^\/events\/[^/]+\/after-event$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      const answers = body.answers as Record<string, string>;
      if (!answers || !/^\d+$/.test(answers.attendance ?? ''))
        throw new ApiError('Enter the number of people who attended.', 422);
      event.after_event = answers;
      event.status = 'closed';
      const card = addFact(
        data,
        [answers.went_well, answers.went_wrong, answers.remember].filter(Boolean).join('\n') ||
          'No additional lessons recorded.',
        `${event.title} debrief`,
      );
      const draft: Draft = {
        type: 'impact_report',
        text: `${event.title}\nAttendance: ${answers.attendance}\nWhat went well: ${answers.went_well}\nWhat to improve: ${answers.went_wrong}\nLessons: ${answers.remember}\n\nDraft — review before submitting.`,
        updated_at: now(),
      };
      event.drafts.impact_report = draft;
      charge(data, 'After-event review');
      result = { draft, review_count: card ? 1 : 0 };
    } else if (/^\/events\/[^/]+$/.test(path)) {
      const event = findEvent(data, path.split('/')[2]);
      if (method === 'PATCH') {
        const fields = body.fields as Partial<EventFields>;
        if (!fields || typeof fields !== 'object')
          throw new ApiError('No changes were supplied.', 422);
        for (const key of Object.keys(fields))
          if (!(key in event.fields)) throw new ApiError('Unknown event field.', 422);
        const changed = (Object.keys(fields) as (keyof EventFields)[]).filter(
          (key) => fields[key]?.trim() !== event.fields[key],
        );
        if (changed.length) {
          event.revision++;
          event.plan_outdated ||= changed.some(
            (key) => !['title', 'date', 'time', 'end_time'].includes(key),
          );
          if (event.plan_outdated && event.status === 'approved') event.status = 'planned';
        }
        event.fields = { ...event.fields, ...fields };
        event.title = event.fields.title;
        event.venue = event.fields.venue;
        event.start = demoTimestamp(event.fields.date, event.fields.time);
        event.end = demoTimestamp(event.fields.date, event.fields.end_time);
      }
      result = event;
    } else if (path === '/roles' && method === 'GET') {
      result = demoRoles(data.members);
    } else if (/^\/events\/[^/]+\/tasks$/.test(path) && method === 'POST') {
      const event = findEvent(data, path.split('/')[2]);
      if (event.status === 'cancelled') throw new ApiError('This event was cancelled.', 409);
      const taskId = `${event.event_id}/manual-${requiredText(body.request_id, 36)}`;
      const asked = {
        title: requiredText(body.title, 200),
        due: requiredText(body.due, 10),
        owner_role: body.owner_role as Role,
      };
      let task = [...event.tasks, ...(event.dismissed_tasks ?? [])].find(
        (t) => t.task_id === taskId,
      );
      if (task && (task.title !== asked.title || task.due !== asked.due))
        throw new ApiError('This task was already saved with different details.', 409);
      if (!task) {
        if (body.revision !== event.revision)
          throw new ApiError('The event changed. Reload it before adding a task.', 409);
        requireClubRole(data.members, asked.owner_role);
        task = {
          task_id: taskId,
          event_id: event.event_id,
          state: 'todo',
          manual: true,
          ...asked,
        };
        event.tasks.push(task);
        event.task_count = event.tasks.length;
      }
      result = task;
    } else if (path.startsWith('/tasks/') && method === 'PATCH') {
      const taskId = path.slice('/tasks/'.length);
      const event = data.events.find((e) =>
        [...e.tasks, ...(e.dismissed_tasks ?? [])].some((t) => t.task_id === taskId),
      );
      const task =
        event &&
        [...event.tasks, ...(event.dismissed_tasks ?? [])].find((t) => t.task_id === taskId);
      if (!task || !event) {
        if (taskId.startsWith('club/') && ['todo', 'done'].includes(String(body.state))) {
          (data.club_tasks ??= {})[taskId] = body.state as 'todo' | 'done';
          save(data);
          return {
            task_id: taskId,
            title: 'Club reminder',
            due: DEMO_TODAY,
            owner_role: 'president',
            state: body.state,
          };
        }
        throw new ApiError('Task not found.', 404);
      }
      if (body.state !== undefined) {
        if (!['todo', 'done', 'due_today', 'overdue'].includes(String(body.state)))
          throw new ApiError('Unknown task state.', 422);
        task.state = body.state as typeof task.state;
      }
      if (body.owner_role !== undefined) {
        requireClubRole(data.members, body.owner_role as Role);
        task.owner_role = body.owner_role as Role;
      }
      if (body.needed !== undefined) {
        // Any task can be dismissed as not needed and restored from the task list (D-304, F-652).
        if (typeof body.needed !== 'boolean') throw new ApiError('Unknown value.', 422);
        const all = [...event.tasks, ...(event.dismissed_tasks ?? [])];
        if (body.needed) delete task.not_needed;
        else task.not_needed = true;
        event.tasks = all.filter((t) => !t.not_needed);
        event.dismissed_tasks = all.filter((t) => t.not_needed);
        event.task_count = event.tasks.length;
      }
      event.tasks_done = event.tasks.filter((t) => t.state === 'done').length;
      event.overdue_tasks = event.tasks.filter((t) => t.state === 'overdue').length;
      result = task;
    } else if (path === '/chat/ask' && method === 'POST') {
      const text = requiredText(body.text, 500);
      const store = loadThreads();
      const thread = threadFor(store, body.thread_id, body.event_id, text, data);
      charge(data, 'Chat');
      const firstName = (
        data.members.find((m) => m.role === session.role)?.name ?? 'Taylor Quinn'
      ).split(' ')[0];
      const eventDetail = thread.event_id ? findEvent(data, thread.event_id) : undefined;
      const earlier = thread.messages;
      const previous = earlier.at(-1)?.reply;
      // C-69: a General question that names one event is answered from it, with an offer to move the chat.
      const meant = thread.event_id ? undefined : eventNamedIn(data.events, text);
      const fromMeant = meant ? answerFromEvent(meant, text, earlier) : undefined;
      // C-70: a question about all the club's events gets a bullet list, one event per line.
      const listing = /\b(which|what|list|all|my|our)\b.*\bevents\b/i.test(text)
        ? ({
            kind: 'chat',
            known: false,
            basis: 'none',
            citations: [],
            text: [
              `Your club has ${data.events.length} events:`,
              ...data.events.map(
                (e) =>
                  `- **${e.title}**, ${formatDate(e.start, true)}${e.venue ? `, ${e.venue}` : ''}`,
              ),
            ].join('\n'),
          } satisfies ChatReply)
        : undefined;
      let reply: ChatReply | undefined =
        (eventDetail ? answerFromEvent(eventDetail, text, earlier) : undefined) ??
        listing ??
        (meant && fromMeant
          ? ({
              kind: 'chat',
              known: false,
              basis: 'none',
              citations: [],
              text: `If you mean ${meant.title}: ${fromMeant.text}`,
              suggested_event: { event_id: meant.event_id, title: meant.title },
            } satisfies ChatReply)
          : undefined) ??
        smallTalk(text, firstName);
      if (
        !reply &&
        /^can you repeat that\??$/i.test(text) &&
        previous?.kind === 'answer' &&
        !previous.event_source
      )
        reply = previous;
      const disputed = /disagree|conflict/i.test(text)
        ? data.review.find((card) => card.updated && card.status === 'pending')
        : undefined;
      const itemId = /last|learn|welcome/i.test(text)
        ? 'kh-demo-welcome'
        : /coffee|cedar|sponsor/i.test(text)
          ? 'kh-demo-coffee'
          : /venue|contact|hostler/i.test(text)
            ? 'kh-demo-contact'
            : '';
      const item = data.knowledge.find(
        (item) => item.item_id === itemId && item.status === 'current',
      );
      reply ??=
        disputed && disputed.alternative
          ? ({
              kind: 'answer',
              known: true,
              text: `Two sources disagree: ${disputed.statement} ${disputed.alternative.statement}`,
              basis: 'disputed',
              citations: [disputed.source, disputed.alternative.source],
              review_id: disputed.id,
              fallback: options.scenario === 'fallback',
            } satisfies ChatReply)
          : item && !/insurance|open.water|unknown|not sure|outside guests/i.test(text)
            ? ({
                kind: 'answer',
                known: true,
                text: item.statement,
                basis: 'verified',
                citations: [{ ...item.sources[0], item_id: item.item_id }],
                fallback: options.scenario === 'fallback',
              } satisfies ChatReply)
            : ({
                kind: 'unknown',
                known: false,
                text: "I don't have that in your club's records yet.",
                basis: 'none',
                ask: {
                  who: 'Student Activities Office or the outgoing cabinet',
                  role: 'Confirm the responsible contact',
                },
                look_in: 'The current official club handbook and approved cabinet notes',
                fallback: options.scenario === 'fallback',
              } satisfies ChatReply);
      thread.messages.push(
        { id: id('msg'), role: 'user', text },
        { id: id('msg'), role: 'assistant', text: reply.text, reply },
      );
      saveThreads(store, thread);
      result = { ...reply, thread_id: thread.id };
    } else if (path === '/chat/teach' && method === 'POST') {
      const text = requiredText(body.text);
      const store = loadThreads();
      const thread = threadFor(store, body.thread_id, body.event_id, text, data);
      const card = addFact(data, text);
      charge(data, 'Learning');
      const reply: ChatReply = { kind: 'learned', text, review_id: card.id };
      thread.messages.push(
        { id: id('msg'), role: 'user', text },
        { id: id('msg'), role: 'assistant', text, reply },
      );
      saveThreads(store, thread);
      result = { ...reply, thread_id: thread.id };
    } else if (path === '/chat/threads' && method === 'GET') {
      const space = url.searchParams.get('event_id') || null;
      result = loadThreads()
        .filter((t) => t.event_id === space)
        .sort((a, b) => b.updated_at.localeCompare(a.updated_at))
        .slice(0, 100)
        .map((t) => ({
          id: t.id,
          title: t.title,
          event_id: t.event_id,
          updated_at: t.updated_at,
          messages: t.messages.length,
        }));
    } else if (/^\/chat\/threads\/[^/]+$/.test(path) && method === 'GET') {
      result = findThread(loadThreads(), path.split('/')[3]);
    } else if (/^\/chat\/threads\/[^/]+$/.test(path) && method === 'PATCH') {
      const store = loadThreads();
      const found = findThread(store, path.split('/')[3]);
      const target = typeof body.event_id === 'string' && body.event_id ? body.event_id : null;
      if (target) findEvent(data, target);
      found.event_id = target;
      storage.setItem(threadsKey, JSON.stringify(store));
      result = {
        id: found.id,
        title: found.title,
        event_id: found.event_id,
        updated_at: found.updated_at,
        messages: found.messages.length,
      };
    } else if (/^\/chat\/threads\/[^/]+$/.test(path) && method === 'DELETE') {
      const store = loadThreads();
      const found = findThread(store, path.split('/')[3]);
      storage.setItem(threadsKey, JSON.stringify(store.filter((t) => t !== found)));
    } else if (path === '/review/deadlines' && method === 'GET') {
      result = []; // the demo reads no OSA mail, so no deadline waits (D-236)
    } else if (/^\/review\/deadlines\/[^/]+$/.test(path) && method === 'POST') {
      throw new ApiError('No deadline with this id waits for your club.', 404);
    } else if (path === '/review' && method === 'GET') {
      const filter = url.searchParams.get('filter');
      result =
        options.scenario === 'empty'
          ? []
          : data.review
              .filter(
                (r) =>
                  ['pending', 'waiting_second_president'].includes(r.status) &&
                  (filter === 'facts'
                    ? ['fact', 'merge', 'rule'].includes(r.type)
                    : filter === 'documents'
                      ? r.type === 'document'
                      : filter === 'plans'
                        ? r.type === 'plan'
                        : true),
              )
              .sort((a, b) => Number(b.type === 'rule') - Number(a.type === 'rule'));
    } else if (/^\/review\/[^/]+$/.test(path) && method === 'POST') {
      const card = data.review.find((r) => r.id === path.split('/')[2]);
      if (!card) throw new ApiError('Review item not found.', 404);
      if (card.status !== 'pending')
        throw new ApiError('This item has already been reviewed.', 409);
      const decision = String(body.decision);
      if (card.type === 'plan') throw new ApiError('Approve this plan from its event page.', 422);
      if (body.shared !== undefined && typeof body.shared !== 'boolean')
        throw new ApiError('Choose whether this knowledge is shared.', 422);
      if (card.type === 'rule' || isShared(card) || body.shared === true) mutateAllowed(true);
      if (
        !body.opened_at ||
        !body.decided_at ||
        new Date(String(body.decided_at)) < new Date(String(body.opened_at))
      )
        throw new ApiError('Please reload this review card.', 422);
      if (decision === 'both' && !String(body.reason ?? '').trim())
        throw new ApiError('Explain when each version is true.', 422);
      card.statement =
        typeof body.edited_text === 'string' && body.edited_text.trim()
          ? body.edited_text.trim()
          : card.statement;
      card.opened_at = String(body.opened_at);
      card.decided_at = String(body.decided_at);
      card.shared = typeof body.shared === 'boolean' ? body.shared : isShared(card);
      card.status = decision === 'reject' ? 'rejected' : 'approved';
      if (decision === 'both' && card.alternative)
        card.statement += `\nAlso true: ${card.alternative.statement}\nContext: ${String(body.reason)}`;
      if (card.status === 'approved' && card.type === 'document') {
        const document = data.knowledge.find((k) => k.status === 'may_be_outdated');
        if (document) {
          document.status = 'current';
          document.last_checked = DEMO_TODAY;
        }
      }
      if (
        card.status === 'approved' &&
        card.type !== 'document' &&
        !(card.type === 'merge' && decision === 'merge')
      )
        data.knowledge.push({
          item_id: id('kh'),
          title: card.title,
          statement:
            decision === 'keep_b' && card.alternative ? card.alternative.statement : card.statement,
          tab: 'tips',
          kind: card.kind,
          scope: card.shared ? 'aub' : 'club',
          sources: [card.source],
          last_checked: DEMO_TODAY,
          status: 'current',
          history: [
            {
              date: DEMO_TODAY,
              description: 'Approved by the demo cabinet',
              actor: roleLabels[session.role],
            },
          ],
          used_in: [],
        });
      result = card;
    } else if (path === '/calendar') {
      const month = url.searchParams.get('month') ?? '2026-10';
      const items: CalendarItem[] = data.events
        .filter((e) => ['approved', 'done', 'closed'].includes(e.status) && !e.plan_outdated)
        .flatMap((e) => [
          {
            item_id: `${e.event_id}/event`,
            event_id: e.event_id,
            kind: 'event' as const,
            title: e.title,
            date: e.fields.date,
            start: e.start,
            end: e.end,
            owner_role: 'all_cabinet' as const,
            status: 'open' as const,
          },
          ...e.tasks.map((t) => ({
            item_id: t.task_id,
            task_id: t.task_id,
            event_id: e.event_id,
            kind: 'task' as const,
            title: t.title,
            date: t.due,
            owner_role: t.owner_role,
            status: t.state === 'done' ? ('done' as const) : ('open' as const),
          })),
        ])
        .filter((i) => i.date.startsWith(month));
      if (options.scenario !== 'empty')
        items.push({
          item_id: `club/rule-check-${month}`,
          task_id: `club/rule-check-${month}`,
          event_id: null,
          kind: 'task',
          title: 'Check the current OSA documents',
          date: `${month}-01`,
          owner_role: 'president',
          status: data.club_tasks?.[`club/rule-check-${month}`] === 'done' ? 'done' : 'open',
        });
      result = {
        items: options.scenario === 'empty' ? [] : items,
        connected: data.connected,
        ...(data.connected ? { synced_at: now() } : {}),
      };
    } else if (path === '/knowledge') {
      const asked = url.searchParams.get('tab');
      const tab = asked === 'sponsors' ? 'contacts' : asked; // old Sponsors links open Contacts (F-605)
      const q = (url.searchParams.get('q') ?? '').toLowerCase();
      result =
        options.scenario === 'empty'
          ? []
          : data.knowledge
              .filter(
                (k) =>
                  k.status !== 'retired' &&
                  (!tab || k.tab === tab) &&
                  `${k.title} ${k.statement}`.toLowerCase().includes(q),
              )
              .map((k) =>
                session.role === 'adviser' && k.contact
                  ? { ...k, contact: { ...k.contact, email: undefined, phone: undefined } }
                  : k,
              );
    } else if (/^\/knowledge\/[^/]+$/.test(path)) {
      const fact = data.knowledge.find((k) => k.item_id === path.split('/')[2]);
      if (!fact) throw new ApiError('This item could not be found in your club.', 404);
      result =
        session.role === 'adviser' && fact.contact
          ? { ...fact, contact: { ...fact.contact, email: undefined, phone: undefined } }
          : fact;
    } else if (path.startsWith('/handover/')) {
      const role = path.split('/')[2] as Role;
      if (!(role in roleLabels)) throw new ApiError('Unknown role.', 404);
      result = {
        role,
        sections: [
          {
            title: 'Your role',
            entries: [
              {
                text: `${roleLabels[role]}: keep decisions clear and hand over the sources behind them.`,
                source: {
                  item_id: 'kh-demo-role-template',
                  label: 'Demo role template',
                  kind: 'document',
                  quote:
                    'Synthetic role checklist: keep decisions and their sources clear for the next officer.',
                },
              },
            ],
          },
          {
            title: 'Club know-how',
            entries: data.knowledge
              .filter(
                (k) =>
                  (['tips', 'rules'].includes(k.tab) || k.section === 'sponsors') &&
                  k.status === 'current',
              )
              .map((k) => ({ text: k.statement, source: k.sources[0] })),
          },
        ],
        gaps: [
          {
            topic: 'Who owns the yearly handover?',
            ask: 'The outgoing president',
            look_in: 'Cabinet meeting notes',
          },
        ],
        ...(data.signoffs[role] &&
        data.signoff_versions?.[role] ===
          JSON.stringify(data.knowledge.filter((k) => k.status === 'current'))
          ? { signed_off_at: data.signoffs[role], signed_off_by: 'Alex Morgan' }
          : {}),
      };
    } else if (path === '/cabinet') {
      if (method === 'POST') {
        mutateAllowed(true);
        const role = String(body.role) as Role;
        if (!(role in roleLabels)) throw new ApiError('Choose a cabinet role.', 422);
        const email = requiredText(body.email, 254);
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))
          throw new ApiError('Enter a valid email address.', 422);
        const member = { member_id: id('m'), name: requiredText(body.name, 120), email, role };
        data.members.push(member);
        result = member;
      } else if (method === 'DELETE') {
        mutateAllowed(true);
        const removing = data.members.find((m) => m.member_id === body.member_id);
        if (
          removing?.role === 'president' &&
          data.members.filter((m) => m.role === 'president').length < 2
        )
          throw new ApiError('Keep at least one president in the cabinet.', 422);
        data.members = data.members.filter((m) => m.member_id !== body.member_id);
      } else result = data.members;
    } else if (path === '/documents' && method === 'POST') {
      mutateAllowed(true);
      const file = (request.body as FormData).get('file');
      if (
        !(file instanceof File) ||
        file.size > 10 * 1024 * 1024 ||
        !/\.(pdf|txt|md|csv|eml|xlsx)$/i.test(file.name)
      )
        throw new ApiError('Choose a supported synthetic document smaller than 10 MB.', 422);
      const document: KnowledgeItem = {
        item_id: id('kh-doc'),
        title: file.name,
        statement: 'Uploaded for review. The contents have not been verified.',
        tab: 'documents',
        kind: 'document',
        scope: 'club',
        sources: [{ item_id: id('kh-upload'), label: file.name, kind: 'document' }],
        last_checked: DEMO_TODAY,
        status: 'may_be_outdated',
        year: '2026–27',
        uploaded_at: now(),
        uploaded_by: data.members.find((m) => m.role === session.role)?.name ?? 'Demo member',
        facts_sent: 1,
        learned: [],
        history: [],
        used_in: [],
      };
      data.knowledge.push(document);
      addFact(data, `Please verify the contents of ${file.name}.`, 'Document upload');
      result = document;
    } else if (path === '/usage') result = data.usage;
    else if (path === '/setup/next' && method === 'POST') {
      mutateAllowed(true);
      if (body.answer !== undefined && data.setup_index < setupQuestions.length) {
        const text = requiredText(body.answer, 2000);
        if (text !== '[skip]') {
          addFact(data, text, `${club.name} setup`);
          charge(data, 'Club setup');
        }
        data.setup_index++;
      }
      if (data.setup_index >= setupQuestions.length) data.setup_complete = true;
      result = {
        question: setupQuestions[data.setup_index] ?? 'Your club is ready to start.',
        index: Math.min(data.setup_index + 1, 10),
        total: 10,
        done: data.setup_complete,
        rules_count: data.knowledge.filter((k) => k.scope === 'aub').length,
      };
    } else if (path.startsWith('/__ui/')) {
      const action = path.slice(6);
      if (action === 'proposal') {
        const row = eventFromBody(data, body).proposal.find((a) => a.field_id === body.field_id);
        if (!row) throw new ApiError('Question not found.', 404);
        row.value = String(body.value);
        row.origin = row.value.trim() ? 'stated' : 'missing';
        delete row.source;
      } else if (action === 'draft') {
        const row = eventFromBody(data, body).drafts[body.type as DraftType];
        if (!row) throw new ApiError('Write the draft first.', 404);
        row.text = String(body.text);
        row.updated_at = now();
      } else if (action === 'leaders') {
        const event = eventFromBody(data, body);
        event.leaders = body.leaders as EventDetail['leaders'];
        event.route = String(body.route);
      } else if (action === 'knowledge-edit') {
        const fact = data.knowledge.find((k) => k.item_id === body.item_id);
        if (!fact) throw new ApiError('Fact not found.', 404);
        fact.history.push({
          date: now().slice(0, 10),
          description: `edit: ${fact.statement}`,
          actor: 'You',
        });
        fact.statement = requiredText(body.text);
        if (body.applies_to === 'event' || body.applies_to === 'club' || body.applies_to === 'both')
          fact.applies_to = body.applies_to;
      } else if (action === 'knowledge-retire') {
        const fact = data.knowledge.find((k) => k.item_id === body.item_id);
        if (!fact) throw new ApiError('Fact not found.', 404);
        fact.status = 'retired';
      } else if (action === 'knowledge-undo') {
        const fact = data.knowledge.find((k) => k.item_id === body.item_id);
        if (!fact) throw new ApiError('Fact not found.', 404);
        if (fact.status === 'retired') fact.status = 'current';
        else {
          const last = fact.history.pop();
          if (last?.description.startsWith('edit: ')) fact.statement = last.description.slice(6);
        }
      } else if (action === 'handover-signoff') {
        mutateAllowed(true);
        data.signoffs[body.role as Role] = now();
        (data.signoff_versions ??= {})[body.role as Role] = JSON.stringify(
          data.knowledge.filter((k) => k.status === 'current'),
        );
      } else if (action === 'google') {
        mutateAllowed(true);
        data.connected = Boolean(body.connected);
      } else if (action === 'member-role') {
        mutateAllowed(true);
        const member = data.members.find((m) => m.member_id === body.member_id);
        if (!member || !(String(body.role) in roleLabels))
          throw new ApiError('Member or role not found.', 404);
        if (
          member.role === 'president' &&
          body.role !== 'president' &&
          data.members.filter((m) => m.role === 'president').length < 2
        )
          throw new ApiError('Assign another president before changing this role.', 422);
        member.role = body.role as Role;
      } else if (action === 'run-continue') {
        const run = data.runs[String(body.run_id)];
        if (!run || run.status !== 'limit_reached')
          throw new ApiError('This run cannot continue.', 409);
        const next = newRun(data, findEvent(data, run.event_id!), 'resumed');
        charge(data, 'Event planning');
        result = { run_id: next.run_id };
      } else if (action === 'run-stop') {
        const run = data.runs[String(body.run_id)];
        if (run) {
          run.status = 'stopped';
          findEvent(data, run.event_id!).agent_run = clone(run);
        }
      } else if (action === 'feedback') {
        (data.feedback ??= []).push({
          id: String(body.id),
          value: String(body.value),
          reason: String(body.reason),
          recorded_at: now(),
        });
      } else throw new ApiError('This action is not available.', 404);
    } else throw new ApiError('This action is not available yet.', 404);
    save(data);
    return clone(result);
  };
}
