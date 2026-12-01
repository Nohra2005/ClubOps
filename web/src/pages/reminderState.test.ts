import { expect, it } from 'vitest';
import { reminderFingerprint } from './reminderState';
import type { Warning } from '../api/types';

it('tracks changed reminders without storing their text', () => {
  const warning = {
    warning_id: 'w1',
    name: 'Election week',
    why: 'Check dates',
    source: { label: 'Rule' },
  } as Warning;
  const saved = reminderFingerprint(warning);
  expect(saved).toBe(reminderFingerprint({ ...warning }));
  expect(saved).not.toContain(warning.name);
  expect(reminderFingerprint({ ...warning, why: 'Different dates' })).not.toBe(saved);
  expect(reminderFingerprint({ ...warning, warning_id: 'w2' })).not.toBe(saved);
});
