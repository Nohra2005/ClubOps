import { roleLabels, type Role } from '../api/types';
import type { ClubRole } from './model';

export interface TaskRoleOption {
  value: Role;
  label: string;
}

/**
 * Who a task of this club can be given to. A task stores a task label, not a role key, so roles sharing a
 * label are one choice named after all of them. Labels no role of the club carries are not offered.
 */
export function taskRoleOptions(
  clubRoles: Pick<ClubRole, 'name' | 'task_label'>[],
): TaskRoleOption[] {
  const names = new Map<Role, string[]>();
  for (const role of clubRoles)
    names.set(role.task_label, [...(names.get(role.task_label) ?? []), role.name]);
  return [...names].map(([value, held]) => ({ value, label: held.join(' / ') }));
}

export function taskRoleName(options: TaskRoleOption[], role: Role): string {
  return options.find((option) => option.value === role)?.label ?? roleLabels[role] ?? role;
}
