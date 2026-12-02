import { ApiError } from '../api/errors';
import { clubFeatures, roles, type ClubFeature, type Role } from '../api/types';

export interface ClubRole {
  key: string;
  name: string;
  task_label: Role;
  features: ClubFeature[];
  base: boolean;
  editable: boolean;
  holders: number;
}
export interface RoleDirectory {
  roles: ClubRole[];
  features: ClubFeature[];
  task_labels: Role[];
}
export type RoleInput = Pick<ClubRole, 'name' | 'features' | 'task_label'>;

export function readRoles(value: unknown): RoleDirectory {
  const bad = () =>
    new ApiError('ClubOps returned an unreadable role list. Refresh to try again.', 502);
  if (!value || typeof value !== 'object') throw bad();
  const data = value as Record<string, unknown>;
  if (
    !Array.isArray(data.roles) ||
    !Array.isArray(data.features) ||
    !Array.isArray(data.task_labels)
  )
    throw bad();
  const result = data.roles.map((item: unknown): ClubRole => {
    if (!item || typeof item !== 'object') throw bad();
    const role = item as ClubRole;
    if (
      typeof role.key !== 'string' ||
      !role.key.trim() ||
      typeof role.name !== 'string' ||
      !role.name.trim() ||
      !roles.includes(role.task_label) ||
      !Array.isArray(role.features) ||
      role.features.some((feature) => typeof feature !== 'string') ||
      typeof role.base !== 'boolean' ||
      typeof role.editable !== 'boolean' ||
      !Number.isSafeInteger(role.holders) ||
      role.holders < 0
    )
      throw bad();
    return {
      key: role.key,
      name: role.name,
      task_label: role.task_label,
      features: clubFeatures.filter((feature) => role.features.includes(feature)),
      base: role.base,
      editable: role.editable,
      holders: role.holders,
    };
  });
  if (new Set(result.map((role) => role.key)).size !== result.length) throw bad();
  return {
    roles: result,
    features: clubFeatures.filter((feature) => (data.features as unknown[]).includes(feature)),
    task_labels: roles.filter(
      (role) =>
        !['president', 'adviser'].includes(role) && (data.task_labels as unknown[]).includes(role),
    ),
  };
}

export const featureLabels: Record<ClubFeature, string> = {
  plan_events: 'Plan and edit events',
  approve_plans: 'Approve plans',
  tasks: 'Update tasks',
  drafts: 'Generate drafts',
  chat: 'Use Chat',
  upload: 'Upload documents and event lessons',
  review_approve: 'Approve knowledge in Review',
  knowledge_edit: 'Edit knowledge',
  inbox: 'Read the club inbox',
  calendar_access: 'Shared calendar access',
};
