/** Published /api/me view validation; server cookies/roles remain the authorization boundary. */
import { ApiError } from './errors';
import { readClubLogo } from './branding';
import { readInvites } from '../handover/invites';
import { readMeTerm } from '../turnover/http';
import { clubFeatures, roles, type ClubFeature, type Me, type Role } from './types';

function incompatible(): never {
  throw new ApiError('ClubOps could not confirm your workspace. Please try again or sign in.', 502);
}

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return incompatible();
  return value as Record<string, unknown>;
}

function text(value: unknown): string {
  return typeof value === 'string' ? value : incompatible();
}

function identity(value: unknown): string {
  const result = text(value);
  return result.trim() ? result : incompatible();
}

function role(value: unknown): Role {
  if (typeof value !== 'string' || !roles.includes(value as Role)) return incompatible();
  return value as Role;
}

function flag(value: unknown): boolean {
  return typeof value === 'boolean' ? value : incompatible();
}

function count(value: unknown): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) return incompatible();
  return value;
}

function features(value: unknown): ClubFeature[] {
  if (!Array.isArray(value) || value.some((item: unknown) => typeof item !== 'string'))
    return incompatible();
  return clubFeatures.filter((feature) => value.includes(feature));
}

function readTerm(value: unknown): Me['term'] {
  try {
    return readMeTerm(value);
  } catch {
    return incompatible();
  }
}

export function readMe(value: unknown): Me {
  const data = object(value);
  const user = object(data.user);
  const club = object(data.club);
  const counts = object(data.counts);
  return {
    user: {
      member_id: identity(user.member_id),
      name: text(user.name),
      email: text(user.email),
      role: role(user.role),
    },
    role: role(data.role),
    ...(data.role_key === undefined ? {} : { role_key: identity(data.role_key) }),
    ...(data.role_name === undefined ? {} : { role_name: identity(data.role_name) }),
    ...(data.features === undefined ? {} : { features: features(data.features) }),
    club: {
      id: identity(club.id),
      name: text(club.name),
      initials: text(club.initials),
      setup_complete: flag(club.setup_complete),
      ...(club.logo === undefined ? {} : { logo: readClubLogo(club.logo) }),
    },
    counts: {
      overdue_events: count(counts.overdue_events),
      review: count(counts.review),
      reminders: count(counts.reminders),
    },
    ...(data.demo === undefined ? {} : { demo: flag(data.demo) }),
    ...(data.term === undefined ? {} : { term: readTerm(data.term) }),
    ...(data.handover_accepted === undefined
      ? {}
      : { handover_accepted: readInvites(data.handover_accepted) }),
  };
}
