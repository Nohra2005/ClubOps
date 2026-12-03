import { describe, expect, it } from 'vitest';
import { taskRoleName, taskRoleOptions } from './taskRoles';

describe('task role choices (J-32, F-423)', () => {
  const options = taskRoleOptions([
    { name: 'President', task_label: 'president' },
    { name: 'Social Media', task_label: 'communications' },
    { name: 'Marketing', task_label: 'communications' },
  ]);

  it("offers only the club's roles, under the club's names", () => {
    expect(options).toEqual([
      { value: 'president', label: 'President' },
      { value: 'communications', label: 'Social Media / Marketing' },
    ]);
  });

  it('still names an owner whose role the club no longer defines', () => {
    expect(taskRoleName(options, 'communications')).toBe('Social Media / Marketing');
    expect(taskRoleName(options, 'sponsorship')).toBe('Sponsorship');
  });
});
