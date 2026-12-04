import type { ApiClient } from '../api/client';
import type { Me } from '../api/types';
import { isScope, readSnapshot, type OsaEventList, type OsaSnapshot } from './protocol';

/** Fresh reads through the existing same-origin, authenticated application client. */
export async function extensionRead(
  api: Pick<ApiClient, 'me' | 'events' | 'event' | 'mode'>,
  current: Me,
  request: { type: string; eventId?: unknown; scope?: unknown },
): Promise<OsaEventList | OsaSnapshot> {
  const me = await api.me();
  if (
    me.club.id !== current.club.id ||
    me.user.member_id !== current.user.member_id ||
    me.role === 'adviser' ||
    (me.features && !me.features.includes('plan_events'))
  )
    throw new Error('Your workspace or permission changed. Refresh ClubOps before filling.');
  const scope = { clubId: me.club.id, memberId: me.user.member_id };
  if (request.type === 'LIST_EVENTS') {
    const events = await api.events();
    const after = await api.me();
    if (
      after.club.id !== scope.clubId ||
      after.user.member_id !== scope.memberId ||
      after.role === 'adviser' ||
      (after.features && !after.features.includes('plan_events'))
    )
      throw new Error('Your session changed. Refresh ClubOps before choosing an event.');
    return {
      scope,
      clubName: me.club.name,
      demo: api.mode === 'demo',
      events: events
        .filter((event) => !['cancelled', 'closed', 'done'].includes(event.status))
        .map((event) => ({ id: event.event_id, title: event.title, start: event.start })),
    };
  }
  if (
    request.type !== 'PREPARE_EVENT' ||
    typeof request.eventId !== 'string' ||
    !request.eventId.trim() ||
    request.eventId.length > 300 ||
    !isScope(request.scope) ||
    request.scope.clubId !== scope.clubId ||
    request.scope.memberId !== scope.memberId
  )
    throw new Error('Choose the event again in your current ClubOps workspace.');
  const event = await api.event(request.eventId);
  if (
    event.event_id !== request.eventId ||
    ['cancelled', 'closed', 'done'].includes(event.status) ||
    event.plan_outdated
  )
    throw new Error(
      'This event is finished, cancelled or needs its plan rebuilt. Open it in ClubOps.',
    );
  if (!event.proposal.length) throw new Error('This event has no saved OSA proposal yet.');
  // Recheck after the event read as sessions may change while a request is in flight.
  const after = await api.me();
  if (
    after.club.id !== scope.clubId ||
    after.user.member_id !== scope.memberId ||
    after.role === 'adviser' ||
    (after.features && !after.features.includes('plan_events'))
  )
    throw new Error('Your session changed. Refresh ClubOps and choose the event again.');
  return readSnapshot({
    version: 1,
    scope,
    clubName: me.club.name,
    eventId: event.event_id,
    title: event.title,
    revision: event.revision,
    demo: api.mode === 'demo',
    answers: event.proposal.map((answer) => ({
      fieldId: answer.field_id,
      label: answer.label,
      // These personal fields are typed on Microsoft Forms, never transferred from ClubOps.
      value: ['q05', 'q08'].includes(answer.field_id) ? '' : answer.value,
      origin: answer.origin,
      file: !!answer.file,
    })),
  });
}
