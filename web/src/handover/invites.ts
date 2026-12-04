/** Handover by invitation: the successor is invited by e-mail, accepts, then the outgoing officer leaves. */
export type InviteStatus = 'pending' | 'accepted' | 'done' | 'cancelled' | 'expired';

export interface HandoverInvite {
  invite_id: string;
  interview_id: string;
  role: string;
  role_name: string;
  name: string;
  email: string;
  status: InviteStatus;
  outgoing_id: string;
  outgoing_name: string;
}

export interface InvitePreview {
  role_name: string;
  club_name: string;
  name: string;
  status: InviteStatus;
}

const STATUSES = ['pending', 'accepted', 'done', 'cancelled', 'expired'];

function text(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

export function readInvite(value: unknown): HandoverInvite | null {
  if (!value || typeof value !== 'object') return null;
  const row = value as Record<string, unknown>;
  if (!text(row.invite_id) || !STATUSES.includes(text(row.status))) return null;
  return {
    invite_id: text(row.invite_id),
    interview_id: text(row.interview_id),
    role: text(row.role),
    role_name: text(row.role_name),
    name: text(row.name),
    email: text(row.email),
    status: text(row.status) as InviteStatus,
    outgoing_id: text(row.outgoing_id),
    outgoing_name: text(row.outgoing_name),
  };
}

export function readInvites(value: unknown): HandoverInvite[] {
  if (!Array.isArray(value)) return [];
  return value.map(readInvite).filter((row): row is HandoverInvite => row !== null);
}

export function readPreview(value: unknown): InvitePreview {
  const row = (value && typeof value === 'object' ? value : {}) as Record<string, unknown>;
  const status = STATUSES.includes(text(row.status))
    ? (text(row.status) as InviteStatus)
    : 'pending';
  return {
    role_name: text(row.role_name),
    club_name: text(row.club_name),
    name: text(row.name),
    status,
  };
}

/** The invitations still waiting on someone: shown to the officer who is being replaced. */
export function openInvite(invites: HandoverInvite[], role: string): HandoverInvite | undefined {
  return invites.find(
    (i) => i.role === role && (i.status === 'pending' || i.status === 'accepted'),
  );
}
