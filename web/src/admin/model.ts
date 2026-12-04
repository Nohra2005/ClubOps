/** J-38: what the platform admin screens read from `/api/admin`. Each reader checks the shape and throws a plain
 * error, so a server change shows as a message and never as a broken screen. No demo data: admin is live only. */

export interface AdminMe {
  kind: 'admin';
  user: { email: string };
}

export interface ClubRequestRow {
  id: string;
  email: string;
  name: string;
  club_name: string;
  club_id: string;
  created_at: string;
  status: 'pending' | 'approved' | 'rejected';
  decided_at: string | null;
  decided_by: string | null;
  reason: string | null;
  email_status: 'sent' | 'failed' | null;
  email_problem?: string | null;
}

export interface AdminPerson {
  member_id: string;
  name: string;
  email: string;
  role: string;
  role_key: string;
  role_name?: string;
}

export interface AdminClub {
  id: string;
  name: string;
  status: 'active' | 'archived';
  created_at: string | null;
  archived_at: string | null;
  archive_reason: string | null;
  president: AdminPerson | null;
  cabinet_size: number;
  logo: boolean;
}

export interface AdminClubDetail extends AdminClub {
  cabinet: AdminPerson[];
  roles: { key: string; name: string; holders: number; base: boolean }[];
}

export interface ActivityRow {
  id: number;
  at: string;
  admin: string;
  action: string;
  target: string;
  reason: string | null;
}

export interface Overview {
  counts: {
    active_clubs: number;
    archived_clubs: number;
    pending_requests: number;
    cabinet_accounts: number;
  };
  recent: ActivityRow[];
}

export interface AdminGmail {
  state: 'not_set_up' | 'not_connected' | 'connected' | 'reconnect';
  can_connect: boolean;
  can_send: boolean;
  renew_by?: string;
}

export class AdminShapeError extends Error {}

type Data = Record<string, unknown>;

function obj(value: unknown): Data {
  if (!value || typeof value !== 'object' || Array.isArray(value))
    throw new AdminShapeError('ClubOps returned an unreadable answer. Reload the page.');
  return value as Data;
}
function str(value: unknown): string {
  if (typeof value !== 'string')
    throw new AdminShapeError('ClubOps returned an unreadable answer.');
  return value;
}
function optStr(value: unknown): string | null {
  return value === null || value === undefined ? null : str(value);
}
function num(value: unknown): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0)
    throw new AdminShapeError('ClubOps returned an unreadable answer.');
  return value;
}
function list(value: unknown): unknown[] {
  if (!Array.isArray(value)) throw new AdminShapeError('ClubOps returned an unreadable answer.');
  return value;
}
function oneOf<T extends string>(value: unknown, options: readonly T[]): T {
  if (typeof value !== 'string' || !options.includes(value as T))
    throw new AdminShapeError('ClubOps returned an unreadable answer.');
  return value as T;
}

export function isAdminMe(value: unknown): value is AdminMe {
  return (
    !!value &&
    typeof value === 'object' &&
    (value as Data).kind === 'admin' &&
    typeof ((value as Data).user as Data | undefined)?.email === 'string'
  );
}

export function readAdminMe(value: unknown): AdminMe {
  if (!isAdminMe(value)) throw new AdminShapeError('This account is not the ClubOps admin.');
  return { kind: 'admin', user: { email: value.user.email } };
}

export function readRequest(value: unknown): ClubRequestRow {
  const d = obj(value);
  return {
    id: str(d.id),
    email: str(d.email),
    name: str(d.name),
    club_name: str(d.club_name),
    club_id: str(d.club_id),
    created_at: str(d.created_at),
    status: oneOf(d.status, ['pending', 'approved', 'rejected'] as const),
    decided_at: optStr(d.decided_at),
    decided_by: optStr(d.decided_by),
    reason: optStr(d.reason),
    email_status:
      d.email_status === null || d.email_status === undefined
        ? null
        : oneOf(d.email_status, ['sent', 'failed'] as const),
    ...(d.email_problem === undefined ? {} : { email_problem: optStr(d.email_problem) }),
  };
}

export const readRequests = (value: unknown) => list(value).map(readRequest);

function readPerson(value: unknown): AdminPerson {
  const d = obj(value);
  return {
    member_id: str(d.member_id),
    name: str(d.name),
    email: str(d.email),
    role: str(d.role),
    role_key: str(d.role_key),
    ...(d.role_name === undefined ? {} : { role_name: str(d.role_name) }),
  };
}

export function readClub(value: unknown): AdminClub {
  const d = obj(value);
  return {
    id: str(d.id),
    name: str(d.name),
    status: oneOf(d.status, ['active', 'archived'] as const),
    created_at: optStr(d.created_at),
    archived_at: optStr(d.archived_at),
    archive_reason: optStr(d.archive_reason),
    president: d.president === null || d.president === undefined ? null : readPerson(d.president),
    cabinet_size: num(d.cabinet_size),
    logo: d.logo === true,
  };
}

export const readClubs = (value: unknown) => list(value).map(readClub);

export function readClubDetail(value: unknown): AdminClubDetail {
  const d = obj(value);
  return {
    ...readClub(d),
    cabinet: list(d.cabinet).map(readPerson),
    roles: list(d.roles).map((r) => {
      const role = obj(r);
      return {
        key: str(role.key),
        name: str(role.name),
        holders: num(role.holders),
        base: role.base === true,
      };
    }),
  };
}

function readActivity(value: unknown): ActivityRow {
  const d = obj(value);
  return {
    id: num(d.id),
    at: str(d.at),
    admin: str(d.admin),
    action: str(d.action),
    target: str(d.target),
    reason: optStr(d.reason),
  };
}

export const readActivityList = (value: unknown) => list(value).map(readActivity);

export function readOverview(value: unknown): Overview {
  const d = obj(value);
  const c = obj(d.counts);
  return {
    counts: {
      active_clubs: num(c.active_clubs),
      archived_clubs: num(c.archived_clubs),
      pending_requests: num(c.pending_requests),
      cabinet_accounts: num(c.cabinet_accounts),
    },
    recent: list(d.recent).map(readActivity),
  };
}

export function readAdminGmail(value: unknown): AdminGmail {
  const d = obj(value);
  return {
    state: oneOf(d.state, ['not_set_up', 'not_connected', 'connected', 'reconnect'] as const),
    can_connect: d.can_connect === true,
    can_send: d.can_send === true,
    ...(typeof d.renew_by === 'string' ? { renew_by: d.renew_by } : {}),
  };
}

const ACTIONS: Record<string, string> = {
  approve_club: 'Approved a club',
  reject_club: 'Rejected a club request',
  email_sent: 'Decision e-mail sent',
  email_failed: 'Decision e-mail failed',
  rename_club: 'Renamed a club',
  archive_club: 'Archived a club',
  restore_club: 'Restored a club',
  remove_member: 'Removed a cabinet account',
  gmail_connect_started: 'Started connecting Gmail',
  gmail_connected: 'Connected Gmail',
  gmail_disconnected: 'Disconnected Gmail',
  cancel_invite: 'Cancelled a handover invitation',
  set_president: 'Put a president back',
};

export function actionLabel(action: string): string {
  return ACTIONS[action] ?? action.replace(/_/g, ' ');
}

/** `club:running-club/m-x` reads as "running-club", `request:req-1` as "request req-1". */
export function targetLabel(target: string): string {
  const [kind, rest = ''] = target.split(':', 2);
  if (kind === 'club') return rest.split('/')[0];
  if (kind === 'request') return `request ${rest}`;
  return target;
}

export function shortDate(iso: string | null): string {
  if (!iso) return 'Before the admin dashboard';
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function initials(name: string): string {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .map((w) => w[0])
      .join('')
      .slice(0, 3)
      .toUpperCase() || '?'
  );
}

/** The fewest characters a reason needs, as the server checks (3 to 500). */
export const reasonOk = (text: string) => text.trim().length >= 3 && text.trim().length <= 500;
