import { describe, expect, it } from 'vitest';
import { readRoles } from './model';

const directory = () => ({
  roles: [
    {
      key: 'logistics',
      name: 'Logistics',
      task_label: 'treasurer',
      features: ['chat'],
      base: false,
      editable: true,
      holders: 0,
    },
  ],
  features: ['chat', 'calendar_access'],
  task_labels: ['treasurer', 'secretary'],
});

describe('club role boundary', () => {
  it('reads the documented custom role without granting unknown future features', () => {
    const data = directory();
    data.roles[0].features.push('unrecognized');
    const result = readRoles(data);
    expect(result.roles[0].features).toEqual(['chat']);
    expect(result.roles[0].holders).toBe(0);
  });
  it('refuses incomplete or duplicate roles before controls can use them', () => {
    expect(() => readRoles({ roles: [] })).toThrow();
    const data = directory();
    data.roles.push({ ...data.roles[0] });
    expect(() => readRoles(data)).toThrow();
    expect(() =>
      readRoles({ ...directory(), roles: [{ ...directory().roles[0], holders: -1 }] }),
    ).toThrow();
  });
  it('does not turn unknown task labels into an authority-bearing default', () => {
    expect(() =>
      readRoles({
        ...directory(),
        roles: [{ ...directory().roles[0], task_label: 'private-unknown-role' }],
      }),
    ).toThrow();
  });
});
