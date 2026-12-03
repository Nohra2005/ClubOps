/** C-39 live turnover (docs/api.md "Cabinet turnover"): request mapping and strict response reading.
 * The server owns authority: the session decides who acts, the club and the role; nothing here is trusted. */
import { ApiError } from '../api/errors';
import { roles, type Member, type Role } from '../api/types';
import type {
  CabinetTerm,
  TurnoverAction,
  TurnoverDraft,
  TurnoverOfficer,
  TurnoverState,
} from './model';

export interface TurnoverRequest {
  method: 'GET' | 'PUT' | 'POST';
  path: string;
  body?: unknown;
}
export interface MeTerm {
  id: string;
  label: string;
  start_date: string;
  end_date: string;
  officer: boolean;
  acknowledged: boolean;
}

function unreadable(): never {
  throw new ApiError('ClubOps returned an unreadable turnover. Refresh before trying again.', 502);
}
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return unreadable();
  return value as Record<string, unknown>;
}
function text(value: unknown): string {
  return typeof value === 'string' && value.trim() ? value : unreadable();
}
function day(value: unknown): string {
  const found = text(value);
  return /^\d{4}-\d{2}-\d{2}$/.test(found) ? found : unreadable();
}
function flag(value: unknown): boolean {
  return typeof value === 'boolean' ? value : unreadable();
}
function role(value: unknown): Role {
  return typeof value === 'string' && roles.includes(value as Role)
    ? (value as Role)
    : unreadable();
}
function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : unreadable();
}
function optionalText(value: unknown): string | undefined {
  return value === undefined ? undefined : text(value);
}

function member(value: unknown): Member {
  const data = object(value);
  const roleKey = optionalText(data.role_key);
  const roleName = optionalText(data.role_name);
  return {
    member_id: text(data.member_id),
    name: text(data.name),
    email: text(data.email),
    role: role(data.role),
    ...(roleKey === undefined ? {} : { role_key: roleKey }),
    ...(roleName === undefined ? {} : { role_name: roleName }),
  };
}
function officer(value: unknown): TurnoverOfficer {
  const data = object(value);
  const memberId = data.member_id;
  if (memberId !== null && memberId !== undefined && typeof memberId !== 'string') unreadable();
  return {
    name: text(data.name),
    email: text(data.email),
    role: role(data.role),
    role_key: text(data.role_key),
    role_name: text(data.role_name),
    member_id: (memberId as string | null | undefined) ?? null,
  };
}
function draft(value: unknown): TurnoverDraft | null {
  if (value === null) return null;
  const data = object(value);
  const phase = data.phase === 'ready' || data.phase === 'draft' ? data.phase : unreadable();
  const keep = data.keep_advisers;
  return {
    id: text(data.id),
    label: text(data.label),
    start_date: day(data.start_date),
    end_date: day(data.end_date),
    officers: list(data.officers).map(officer),
    phase,
    review_outdated: flag(data.review_outdated),
    activation_open: flag(data.activation_open),
    keep_advisers: keep === null ? null : list(keep).map(text),
  };
}
function term(value: unknown): CabinetTerm {
  const data = object(value);
  return {
    id: text(data.id),
    label: text(data.label),
    start_date: day(data.start_date),
    end_date: day(data.end_date),
    activated_at: text(data.activated_at),
    members: list(data.members).map(member),
    previous_members: list(data.previous_members).map(member),
    acknowledged: list(data.acknowledged).map(text),
  };
}

export function readTurnover(value: unknown): TurnoverState {
  const data = object(value);
  if (
    typeof data.revision !== 'number' ||
    !Number.isSafeInteger(data.revision) ||
    data.revision < 0
  )
    unreadable();
  return {
    revision: data.revision as number,
    today: day(data.today),
    can_manage: flag(data.can_manage),
    draft: draft(data.draft),
    active: data.active === null ? null : term(data.active),
    history: list(data.history).map(term),
    advisers: list(data.advisers).map((item) => {
      const adviser = object(item);
      return {
        member_id: text(adviser.member_id),
        name: text(adviser.name),
        email: text(adviser.email),
      };
    }),
    ...(data.session_ended === undefined ? {} : { session_ended: flag(data.session_ended) }),
  };
}

export function readMeTerm(value: unknown): MeTerm | null {
  if (value === null) return null;
  const data = object(value);
  return {
    id: text(data.id),
    label: text(data.label),
    start_date: day(data.start_date),
    end_date: day(data.end_date),
    officer: flag(data.officer),
    acknowledged: flag(data.acknowledged),
  };
}

/** The published route for one president action. `request_id` must be reused when an activation is retried. */
export function turnoverRequest(action: TurnoverAction): TurnoverRequest {
  switch (action.kind) {
    case 'save':
      return {
        method: 'PUT',
        path: '/turnover/draft',
        body: {
          revision: action.revision,
          ...(action.id ? { draft_id: action.id } : {}),
          label: action.input.label,
          start_date: action.input.start_date,
          end_date: action.input.end_date,
          officers: action.input.officers.map(({ name, email, role, role_key }) =>
            role_key ? { name, email, role_key } : { name, email, role },
          ),
        },
      };
    case 'review':
    case 'cancel':
      return {
        method: 'POST',
        path: `/turnover/draft/${action.kind}`,
        body: { draft_id: action.id, revision: action.revision },
      };
    case 'activate':
      if (!action.request_id || !/^[A-Za-z0-9_-]{8,80}$/.test(action.request_id))
        throw new ApiError('Refresh before activating this term.', 422);
      return {
        method: 'POST',
        path: '/turnover/activate',
        body: { draft_id: action.id, revision: action.revision, request_id: action.request_id },
      };
    case 'acknowledge':
      return { method: 'POST', path: '/turnover/acknowledge', body: { term_id: action.id } };
    default:
      throw new ApiError('Choose a valid turnover action.', 422);
  }
}

export function activationToken() {
  return crypto.randomUUID();
}
