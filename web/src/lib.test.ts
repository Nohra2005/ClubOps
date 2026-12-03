import { expect, it } from 'vitest';
import { eventFor } from './api/fixtures';
import { formatTime, proposalLine, proposalSummary, todayInBeirut } from './lib';

it('keeps the event time consistent with its confirmed fields across Beirut winter time', () => {
  for (const date of ['2026-10-22', '2026-11-05']) {
    const event = eventFor('ev-time-check', 'Synthetic event', date, 'draft');
    expect(formatTime(event.start)).toBe(event.fields.time);
    expect(formatTime(event.end)).toBe(event.fields.end_time);
  }
});

it('uses the Beirut date near the UTC day boundary', () => {
  expect(todayInBeirut(new Date('2026-10-22T22:30:00Z'))).toBe('2026-10-23');
});

it('counts what the proposal still needs and marks files as attached by a person (F-632)', () => {
  const row = { field_id: 'q09', label: 'Title', value: 'Run', origin: 'stated' as const };
  const rows = [
    row,
    { ...row, field_id: 'q05', value: '', origin: 'missing' as const },
    { ...row, field_id: 'q12', origin: 'inferred' as const },
    { ...row, field_id: 'q29', value: '', origin: 'missing' as const, file: true },
  ];
  expect(proposalSummary(rows)).toBe(
    '4 questions. You still have: 1 to fill, 1 guessed or assumed to check, 1 file to attach if needed.',
  );
  expect(proposalLine(rows[3])).toContain('[Attach the file on the OSA form]');
  expect(proposalSummary([row])).toContain('Every answer is filled');
});

it('counts speaker words with a part not given as still to fill (F-648)', () => {
  const row = {
    field_id: 'q21',
    label: 'Speakers',
    value: 'name not given, nationality not given, Injury care',
    origin: 'missing' as const,
  };
  expect(proposalSummary([row])).toBe('1 questions. You still have: 1 to fill.');
});
