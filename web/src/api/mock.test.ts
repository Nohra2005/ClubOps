import { beforeEach, describe, expect, it } from 'vitest';
import { ApiClient } from './client';
import { createMockTransport, type StorageLike } from './mock';
import { DEMO_TODAY } from './fixtures';
import { unfilledFields } from './types';

let storage: StorageLike;
beforeEach(() => {
  const values = new Map<string, string>();
  storage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => {
      values.set(key, value);
    },
  };
});
const client = (club = 'running-club', role = 'president' as const) =>
  new ApiClient(createMockTransport(storage, { club, role }, { delay: 0 }), 'demo');

describe('synthetic API safety boundaries', () => {
  it('F-728: the after-event form and impact report work before the event date', async () => {
    const api = client();
    const future = (await api.events()).find((e) => e.start.slice(0, 10) > DEMO_TODAY);
    expect(future).toBeTruthy();
    const result = await api.afterEvent(future!.event_id, { attendance: '12' });
    expect(result.draft.type).toBe('impact_report');
  });
  it('lists late tasks with owner, event and days late, most late first (D-282)', async () => {
    const late = await client().lateTasks();
    expect(late.length).toBeGreaterThan(0);
    expect(late[0]).toMatchObject({ title: 'Confirm the meeting point' });
    expect(late[0].days_late).toBeGreaterThan(0);
    expect(late.every((t, i) => i === 0 || late[i - 1].days_late >= t.days_late)).toBe(true);
  });
  it('accepts a starter text document as unverified and leaves its proposed contents in Review', async () => {
    const api = client('asme');
    const result = await api.upload(new File(['Synthetic club constitution'], 'constitution.md'));
    expect(result.tab).toBe('documents');
    expect(result.status).toBe('may_be_outdated');
    expect((await api.review()).some((card) => card.status === 'pending')).toBe(true);
  });
  it('keeps an upload under Documents with who sent it (F-606)', async () => {
    const api = client('asme');
    await api.upload(new File(['Synthetic minutes'], 'minutes.md'));
    const [doc] = (await api.knowledge('documents')).filter((d) => d.title === 'minutes.md');
    expect(doc.uploaded_by).toBeTruthy();
    expect(doc.learned).toEqual([]);
  });
  it('lists sponsors under Contacts in their own section (F-605)', async () => {
    const contacts = await client().knowledge('contacts');
    expect(contacts.find((k) => k.section === 'sponsors')?.title).toContain('Cedar Coffee');
    expect(contacts.some((k) => k.section === 'vendors')).toBe(true);
  });
  it('resumes setup without spending and skips without proposing or charging', async () => {
    const api = client('asme');
    const before = await api.usage();
    expect((await api.setup()).index).toBe(1);
    expect((await api.setup()).index).toBe(1);
    expect((await api.setup('[skip]')).index).toBe(2);
    expect(await api.review()).toEqual([]);
    expect(await api.usage()).toEqual(before);
    await expect(api.setup(' ')).rejects.toMatchObject({ status: 422 });
    expect((await api.setup()).index).toBe(2);
    await api.setup('Synthetic society in the example faculty.');
    const restarted = client('asme');
    expect((await restarted.setup()).index).toBe(3);
    expect((await restarted.review())[0].status).toBe('pending');
    expect((await api.usage()).calls).toBe(before.calls + 1);
  });
  it('answers a greeting as plain chat and saves conversations per space, member and club', async () => {
    const api = client();
    const hello = await api.ask('hi');
    expect(hello).toMatchObject({ kind: 'chat', known: false, citations: [] });
    expect(hello.thread_id).toBeTruthy();
    const unknown = await api.ask('Who handles open-water insurance?', {
      threadId: hello.thread_id,
    });
    expect(unknown.kind).toBe('unknown');
    expect(unknown.thread_id).toBe(hello.thread_id);
    const listed = await api.chatThreads(null);
    expect(listed).toMatchObject([{ id: hello.thread_id, title: 'hi', messages: 4 }]);
    const thread = await api.chatThread(hello.thread_id!);
    expect(thread.messages.map((m) => m.role)).toEqual(['user', 'assistant', 'user', 'assistant']);
    const event = (await api.events())[0];
    const inEvent = await api.ask('When is this event?', { eventId: event.event_id });
    expect(inEvent.kind).toBe('answer');
    expect(await api.chatThreads(event.event_id)).toHaveLength(1);
    expect(await api.chatThreads(null)).toHaveLength(1);
    // F-552: teaching first in an event's space files the new conversation under that event.
    const taught = await api.teach('We always book the hall three weeks ahead.', {
      eventId: event.event_id,
    });
    expect((await api.chatThreads(event.event_id)).map((t) => t.id)).toContain(taught.thread_id);
    expect(await api.chatThreads(null)).toHaveLength(1);
    await expect(client('asme').chatThread(hello.thread_id!)).rejects.toMatchObject({
      status: 404,
    });
    expect(await client('asme').chatThreads(null)).toEqual([]);
    await api.deleteChatThread(hello.thread_id!);
    expect(await api.chatThreads(null)).toEqual([]);
    await expect(api.chatThread(hello.thread_id!)).rejects.toMatchObject({ status: 404 });
  });
  it('F-557: answers a General question about one event from it and moves the chat there', async () => {
    const api = client();
    const reply = await api.ask('When is the sunset run?');
    expect(reply).toMatchObject({ kind: 'chat', suggested_event: { title: 'Sunset campus run' } });
    expect(reply.text).toMatch(/^If you mean Sunset campus run: /);
    const eventId = reply.suggested_event!.event_id;
    expect((await api.ask('When is the run?')).suggested_event).toBeUndefined(); // two runs: ambiguous
    const moved = await api.moveChatThread(reply.thread_id!, eventId);
    expect(moved.event_id).toBe(eventId);
    expect((await api.chatThreads(eventId)).map((t) => t.id)).toContain(reply.thread_id);
    expect((await api.chatThreads(null)).map((t) => t.id)).not.toContain(reply.thread_id);
    await expect(api.moveChatThread(reply.thread_id!, 'no-such-event')).rejects.toMatchObject({
      status: 404,
    });
  });
  it('does not borrow another club’s chat answers or generated event tips', async () => {
    const asme = client('asme');
    expect((await asme.ask('What did we learn from the last run?')).kind).toBe('unknown');
    expect((await asme.ask('What does Cedar Coffee need?')).kind).toBe('unknown');
    const planned = await asme.plan('A synthetic ASME workshop');
    const run = await asme.run(planned.run_id);
    const event = await asme.event(run.event_id!);
    expect(JSON.stringify(event)).not.toContain('Cedar Coffee');
    expect(event.tips).toEqual([]);
    expect(event.task_count).toBe(event.tasks.length);
  });
  it('invalidates a guide sign-off when approved knowledge changes', async () => {
    const api = client();
    await api.signOff('president');
    expect((await api.handover('president')).signed_off_at).toBeTruthy();
    await api.decide('review-coffee', {
      decision: 'approve',
      opened_at: '2026-10-22T10:00:00Z',
      decided_at: '2026-10-22T10:01:00Z',
    });
    expect((await api.handover('president')).signed_off_at).toBeUndefined();
  });
  it('retires a fact at once and undo brings it back', async () => {
    const api = client();
    await api.retire('kh-demo-venue');
    expect((await api.fact('kh-demo-venue')).status).toBe('retired');
    await api.undoFact('kh-demo-venue');
    expect((await api.fact('kh-demo-venue')).status).toBe('current');
  });
  it('isolates persisted workspaces and refuses cross-club deep links', async () => {
    const running = client();
    const asme = client('asme');
    expect((await running.events()).length).toBeGreaterThan(0);
    expect(await asme.events()).toEqual([]);
    await expect(asme.event('ev-sunset-run')).rejects.toMatchObject({ status: 404 });
    await running.teach('A private synthetic running-club lesson.');
    expect(await asme.review()).toEqual([]);
  });
  it('does not spend or create calendar items when pages are read', async () => {
    const api = client();
    const before = await api.usage();
    await api.events();
    await api.knowledge('tips');
    await api.handover('president');
    await api.review();
    expect(await api.usage()).toEqual(before);
    expect((await api.calendar('2026-10')).items.some((i) => i.event_id === 'ev-sunset-run')).toBe(
      false,
    );
    await api.approvePlan('ev-sunset-run', 1);
    expect((await api.calendar('2026-10')).items.some((i) => i.event_id === 'ev-sunset-run')).toBe(
      true,
    );
  });
  it('refuses stale plan approval after editing details', async () => {
    const api = client();
    await api.editEvent('ev-sunset-run', { title: 'Changed event' });
    await expect(api.approvePlan('ev-sunset-run', 1)).rejects.toMatchObject({ status: 409 });
  });
  it('refuses approval while an event detail is still open, as the server does (F-645)', async () => {
    const api = client();
    const replan = async (fields: Parameters<typeof api.editEvent>[1]) => {
      await api.editEvent('ev-sunset-run', fields);
      const { run_id } = await api.rebuild('ev-sunset-run');
      while ((await api.run(run_id)).status === 'working');
      return api.event('ev-sunset-run');
    };
    const open = await replan({ sponsors: '' });
    expect(unfilledFields(open.fields)).toEqual(['sponsors']);
    await expect(api.approvePlan(open.event_id, open.revision)).rejects.toMatchObject({
      status: 422,
    });
    const filled = await replan({ sponsors: 'no' });
    expect((await api.approvePlan(filled.event_id, filled.revision)).status).toBe('approved');
  });
  it('counts only empty details as open: "None", "no" and 0 are answers (F-645)', () => {
    const filled = { title: 'Run', budget: '0', sponsors: 'no', partner_clubs: 'None' };
    expect(unfilledFields({ ...filled, catering: ' ', has_prizes: '' } as never)).toEqual([
      'catering',
      'has_prizes',
    ]);
  });
  it('uses the current president approval contract for shared proposals', async () => {
    const api = client();
    const card = await api.decide('review-rule', {
      decision: 'approve',
      opened_at: '2026-10-22T10:00:00Z',
      decided_at: '2026-10-22T10:01:00Z',
    });
    expect(card.status).toBe('approved');
    expect(card.shared).toBe(true);
    expect((await api.review()).find((r) => r.id === card.id)).toBeUndefined();
  });
  it('keeps a president choice private and rejects non-president sharing before mutation', async () => {
    const api = client();
    const dates = { opened_at: '2026-10-22T10:00:00Z', decided_at: '2026-10-22T10:01:00Z' };
    const member = new ApiClient(
      createMockTransport(storage, { club: 'running-club', role: 'secretary' }, { delay: 0 }),
      'demo',
    );
    await api.review();
    await expect(
      member.decide('review-coffee', { ...dates, decision: 'approve', shared: true }),
    ).rejects.toMatchObject({ status: 403 });
    await expect(
      member.decide('review-rule', { ...dates, decision: 'approve', shared: false }),
    ).rejects.toMatchObject({ status: 403 });
    expect((await api.review()).find((r) => r.id === 'review-coffee')?.status).toBe('pending');
    const kept = await api.decide('review-rule', { ...dates, decision: 'approve', shared: false });
    expect(kept.shared).toBe(false);
    expect((await api.knowledge('')).find((r) => r.title === kept.title)?.scope).toBe('club');
  });
  it('rejects adviser mutations and strips cabinet contact details', async () => {
    const api = new ApiClient(
      createMockTransport(storage, { club: 'running-club', role: 'adviser' }, { delay: 0 }),
      'demo',
    );
    await expect(api.teach('An unapproved fact')).rejects.toMatchObject({ status: 403 });
    expect((await api.knowledge('contacts'))[0].contact?.email).toBeUndefined();
    expect((await api.fact('kh-demo-contact')).contact?.phone).toBeUndefined();
  });
});

describe('cancel and delete', () => {
  it('cancels an approved event and deletes it only afterwards', async () => {
    const api = client();
    await api.approvePlan('ev-sunset-run', 1);
    await expect(api.deleteEvent('ev-sunset-run')).rejects.toMatchObject({ status: 409 });
    expect((await api.cancelEvent('ev-sunset-run')).status).toBe('cancelled');
    await api.deleteEvent('ev-sunset-run');
    expect((await api.events()).some((e) => e.event_id === 'ev-sunset-run')).toBe(false);
  });
});
