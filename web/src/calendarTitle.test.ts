import { describe, expect, it } from 'vitest';
import { calendarTitle } from './calendarTitle';
import type { CalendarItem } from './api/types';

const task: CalendarItem = {
  item_id: 'task-1',
  event_id: 'synthetic-event-123456',
  kind: 'task',
  title: 'Campus fun run [123456]: Book the venue',
  date: '2026-12-04',
  owner_role: 'president',
  status: 'open',
};
describe('calendar task labels', () => {
  it('puts the task first, keeps event context and removes the internal prefix', () => {
    expect(calendarTitle(task)).toBe('Book the venue ? Campus fun run');
  });
  it('preserves club-wide, event and nonmatching labels', () => {
    expect(calendarTitle({ ...task, event_id: null })).toBe(task.title);
    expect(calendarTitle({ ...task, kind: 'event' })).toBe(task.title);
    expect(calendarTitle({ ...task, title: 'Book [outdoor] venue: morning' })).toBe(
      'Book [outdoor] venue: morning',
    );
  });
});
