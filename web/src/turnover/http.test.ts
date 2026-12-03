import { describe, expect, it, vi } from 'vitest';
import { ApiClient } from '../api/client';
import { readMe } from '../api/session-response';
import { readMeTerm, readTurnover, turnoverRequest } from './http';

/** Synthetic server replies in the published C-39 shape (docs/api.md, "Cabinet turnover"). */
const member = (id: string, role = 'president') => ({
  member_id: id,
  name: `Synthetic ${id}`,
  email: `${id}@example.org`,
  role,
  role_key: role,
  role_name: 'President',
});
const state = (over: Record<string, unknown> = {}) => ({
  revision: 3,
  today: '2026-10-05',
  can_manage: true,
  draft: {
    id: 'term-abc',
    label: 'Spring 2027',
    start_date: '2026-10-01',
    end_date: '2027-06-30',
    officers: [
      {
        name: 'Synthetic Next',
        email: 'next@example.org',
        role: 'president',
        role_key: 'president',
        role_name: 'President',
        member_id: null,
      },
    ],
    keep_advisers: null,
    phase: 'ready',
    review_outdated: false,
    activation_open: true,
    updated_at: '2026-10-05T09:00:00+00:00',
  },
  active: null,
  history: [
    {
      id: 'term-old',
      label: 'Autumn 2026',
      start_date: '2026-01-01',
      end_date: '2026-06-30',
      status: 'archived',
      activated_at: '2026-01-01T09:00:00+00:00',
      activated_by: 'm-a',
      ended_at: '2026-07-01T09:00:00+00:00',
      members: [member('m-a')],
      previous_members: [],
      acknowledged: ['m-a'],
    },
  ],
  advisers: [{ member_id: 'm-adv', name: 'Synthetic Adviser', email: 'adv@example.org' }],
  ...over,
});

describe('C-39 live turnover adapter', () => {
  it('reads the published state, keeping server dates and permissions', () => {
    const read = readTurnover(state());
    expect(read.draft?.phase).toBe('ready');
    expect(read.draft?.activation_open).toBe(true);
    expect(read.draft?.officers[0]).toMatchObject({ role_key: 'president', member_id: null });
    expect(read.history[0].members[0].role_name).toBe('President');
    expect(read.today).toBe('2026-10-05');
    expect(read.can_manage).toBe(true);
    expect(readTurnover(state({ session_ended: true })).session_ended).toBe(true);
  });

  it('refuses replies that do not match the contract', () => {
    for (const bad of [
      null,
      state({ revision: -1 }),
      state({ today: 'Tuesday' }),
      state({ can_manage: 'yes' }),
      state({ draft: { ...state().draft, phase: 'active' } }),
      state({ history: [{ ...state().history[0], members: [{ member_id: 'm-x' }] }] }),
      state({ advisers: 'none' }),
    ])
      expect(() => readTurnover(bad)).toThrow('unreadable turnover');
  });

  it('maps each president action to one published route without actor, role or club', () => {
    const save = turnoverRequest({
      kind: 'save',
      revision: 2,
      id: 'term-abc',
      input: {
        label: 'Spring 2027',
        start_date: '2026-10-01',
        end_date: '2027-06-30',
        officers: [
          { name: 'A', email: 'a@example.org', role: 'president', role_key: 'president' },
          { name: 'B', email: 'b@example.org', role: 'events' },
        ],
      },
    });
    expect(save).toEqual({
      method: 'PUT',
      path: '/turnover/draft',
      body: {
        revision: 2,
        draft_id: 'term-abc',
        label: 'Spring 2027',
        start_date: '2026-10-01',
        end_date: '2027-06-30',
        officers: [
          { name: 'A', email: 'a@example.org', role_key: 'president' },
          { name: 'B', email: 'b@example.org', role: 'events' },
        ],
      },
    });
    expect(turnoverRequest({ kind: 'review', revision: 3, id: 'term-abc' })).toEqual({
      method: 'POST',
      path: '/turnover/draft/review',
      body: { draft_id: 'term-abc', revision: 3 },
    });
    expect(turnoverRequest({ kind: 'cancel', revision: 3, id: 'term-abc' }).path).toBe(
      '/turnover/draft/cancel',
    );
    expect(
      turnoverRequest({
        kind: 'activate',
        revision: 4,
        id: 'term-abc',
        request_id: 'req-12345678',
      }),
    ).toEqual({
      method: 'POST',
      path: '/turnover/activate',
      body: { draft_id: 'term-abc', revision: 4, request_id: 'req-12345678' },
    });
    expect(() => turnoverRequest({ kind: 'activate', revision: 4, id: 'term-abc' })).toThrow();
    expect(turnoverRequest({ kind: 'acknowledge', id: 'term-abc' })).toEqual({
      method: 'POST',
      path: '/turnover/acknowledge',
      body: { term_id: 'term-abc' },
    });
  });

  it('a retried activation repeats the same idempotency token', async () => {
    const transport = vi
      .fn()
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValueOnce(state({ draft: null, session_ended: false }));
    const api = new ApiClient(transport, 'http');
    const action = {
      kind: 'activate' as const,
      revision: 4,
      id: 'term-abc',
      request_id: 'req-12345678',
    };
    await expect(api.changeTurnover(action)).rejects.toThrow('network');
    await api.changeTurnover(action);
    expect(transport.mock.calls[0][1].body).toEqual(transport.mock.calls[1][1].body);
  });

  it('acknowledges only the confirmed term of the signed-in session', async () => {
    const term = {
      id: 'term-abc',
      label: 'Spring 2027',
      start_date: '2026-10-01',
      end_date: '2027-06-30',
      officer: true,
      acknowledged: true,
    };
    const ok = vi.fn().mockResolvedValue(term);
    await new ApiClient(ok, 'http').acknowledgeTerm('term-abc');
    expect(ok).toHaveBeenCalledWith('/turnover/acknowledge', {
      method: 'POST',
      body: { term_id: 'term-abc' },
      publicErrorDetail: 'plain',
    });
    const unconfirmed = vi.fn().mockResolvedValue({ ...term, acknowledged: false });
    await expect(
      new ApiClient(unconfirmed, 'http').acknowledgeTerm('term-abc'),
    ).rejects.toMatchObject({ status: 502 });
  });

  it('/me carries the server term and never a demo term', () => {
    const base = {
      user: { member_id: 'm-a', name: 'A', email: 'a@example.org', role: 'treasurer' },
      role: 'treasurer',
      club: { id: 'running-club', name: 'Running Club', initials: 'RC', setup_complete: true },
      counts: { overdue_events: 0, review: 0, reminders: 0 },
      demo_term: {
        id: 'forged',
        label: 'Forged',
        start_date: '2026-01-01',
        end_date: '2026-12-31',
        acknowledged: false,
      },
    };
    const term = {
      id: 'term-abc',
      label: 'Spring',
      start_date: '2026-10-01',
      end_date: '2027-06-30',
      officer: true,
      acknowledged: false,
    };
    const me = readMe({ ...base, term });
    expect(me.term).toEqual(term);
    expect(me.demo_term).toBeUndefined();
    expect(readMe({ ...base, term: null }).term).toBeNull();
    expect(() => readMe({ ...base, term: { ...term, officer: 'yes' } })).toThrow();
    expect(readMeTerm(null)).toBeNull();
  });
});
