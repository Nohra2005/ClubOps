import { describe, expect, it, vi } from 'vitest';
import { clubs, createWorkspace } from '../api/fixtures';
import type { Me } from '../api/types';
import { extensionRead } from './transfer';
import { isOsaForm, OSA_FORM_URL, readSnapshot } from './protocol';

function fixture() {
  const workspace = createWorkspace('running-club');
  const me = {
    user: workspace.members[0],
    role: 'president',
    features: ['plan_events'],
    club: clubs[0],
  } as Me;
  const event = structuredClone(workspace.events[0]);
  event.status = 'planned';
  event.plan_outdated = false;
  const api = {
    mode: 'http' as const,
    me: vi.fn(async () => me),
    events: vi.fn(async () => [event]),
    event: vi.fn(async () => event),
  };
  return { api, me, event, scope: { clubId: me.club.id, memberId: me.user.member_id } };
}

describe('OSA transfer boundaries', () => {
  it('reads the current saved proposal on every fill, excludes ID/phone and exports no unrelated event data', async () => {
    const { api, me, event, scope } = fixture();
    event.proposal.find((answer) => answer.field_id === 'q05')!.value = '900000000';
    event.proposal.find((answer) => answer.field_id === 'q08')!.value = '00000000';
    const request = { type: 'PREPARE_EVENT', eventId: event.event_id, scope };
    const first = readSnapshot(await extensionRead(api, me, request));
    event.revision += 1;
    event.proposal.find((answer) => answer.field_id === 'q09')!.value = 'Updated synthetic title';
    const next = readSnapshot(await extensionRead(api, me, request));
    expect(next.revision).toBe(first.revision + 1);
    expect(next.answers.find((answer) => answer.fieldId === 'q09')!.value).toBe(
      'Updated synthetic title',
    );
    expect(next.answers.find((answer) => answer.fieldId === 'q05')!.value).toBe('');
    expect(next.answers.find((answer) => answer.fieldId === 'q08')!.value).toBe('');
    expect(next).not.toHaveProperty('tasks');
    expect(next).not.toHaveProperty('sources');
    expect(api.event).toHaveBeenCalledTimes(2);
  });
  it.each(['adviser', 'permission', 'club', 'member'])(
    'rejects a changed %s before reading the event',
    async (kind) => {
      const { api, me, event, scope } = fixture();
      const changed = structuredClone(me);
      if (kind === 'adviser') changed.role = 'adviser';
      if (kind === 'permission') changed.features = [];
      if (kind === 'club') changed.club.id = 'another-synthetic-club';
      if (kind === 'member') changed.user.member_id = 'another-synthetic-member';
      api.me.mockResolvedValue(changed);
      await expect(
        extensionRead(api, me, { type: 'PREPARE_EVENT', eventId: event.event_id, scope }),
      ).rejects.toThrow();
      expect(api.event).not.toHaveBeenCalled();
    },
  );
  it('rejects an account switch while reading the event', async () => {
    const { api, me, event, scope } = fixture();
    api.me
      .mockResolvedValueOnce(me)
      .mockResolvedValueOnce({ ...me, user: { ...me.user, member_id: 'changed' } });
    await expect(
      extensionRead(api, me, { type: 'PREPARE_EVENT', eventId: event.event_id, scope }),
    ).rejects.toThrow('session changed');
  });
  it.each(['cancelled', 'closed', 'done', 'outdated'])('refuses a %s event', async (state) => {
    const { api, me, event, scope } = fixture();
    if (state === 'outdated') event.plan_outdated = true;
    else event.status = state as typeof event.status;
    await expect(
      extensionRead(api, me, { type: 'PREPARE_EVENT', eventId: event.event_id, scope }),
    ).rejects.toThrow();
  });
  it('requires the selected club/member scope and forwards API failures without inventing answers', async () => {
    const { api, me, event, scope } = fixture();
    await expect(
      extensionRead(api, me, {
        type: 'PREPARE_EVENT',
        eventId: event.event_id,
        scope: { ...scope, clubId: 'other' },
      }),
    ).rejects.toThrow();
    expect(api.event).not.toHaveBeenCalled();
    api.event.mockRejectedValue(new Error('Session ended'));
    await expect(
      extensionRead(api, me, { type: 'PREPARE_EVENT', eventId: event.event_id, scope }),
    ).rejects.toThrow('Session ended');
  });
  it('accepts only the exact supported response page', () => {
    expect(isOsaForm(OSA_FORM_URL)).toBe(true);
    for (const url of [
      OSA_FORM_URL.replace('https:', 'http:'),
      OSA_FORM_URL.replace('forms.cloud.microsoft', 'forms.cloud.microsoft.evil.invalid'),
      OSA_FORM_URL.replace('ResponsePage', 'DesignPage'),
      OSA_FORM_URL + 'wrong',
      OSA_FORM_URL + '&id=another-form',
      'not a URL',
    ])
      expect(isOsaForm(url)).toBe(false);
  });
  it('rejects duplicate, oversize and malformed transfer fields', async () => {
    const { api, me, event, scope } = fixture();
    const snapshot = readSnapshot(
      await extensionRead(api, me, { type: 'PREPARE_EVENT', eventId: event.event_id, scope }),
    );
    expect(() =>
      readSnapshot({ ...snapshot, answers: [snapshot.answers[0], snapshot.answers[0]] }),
    ).toThrow();
    expect(() =>
      readSnapshot({ ...snapshot, answers: [{ ...snapshot.answers[0], value: 'x'.repeat(3001) }] }),
    ).toThrow();
    expect(() =>
      readSnapshot({ ...snapshot, answers: [{ ...snapshot.answers[0], fieldId: 'q09;submit()' }] }),
    ).toThrow();
    expect(() => readSnapshot({ ...snapshot, revision: NaN })).toThrow();
  });
});
