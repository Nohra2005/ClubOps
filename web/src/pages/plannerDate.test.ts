import { describe, expect, it } from 'vitest';
import { pastStartInText, pastStartQuestion } from './plannerDate';

const now = new Date('2026-12-04T22:30:00Z');

describe('planner start dates', () => {
  it('uses the Beirut date and time at submission', () => {
    expect(pastStartQuestion('2026-12-04', '', now)).toContain('was yesterday');
    expect(pastStartQuestion('2026-12-05', '00:29', now)).toContain('later time');
    expect(pastStartQuestion('2026-12-05', '00:30', now)).toBeUndefined();
    expect(pastStartQuestion('2026-12-05', '', now)).toBeUndefined();
    expect(pastStartQuestion('2026-12-06', '00:00', now)).toBeUndefined();
  });

  it('recognizes a single proposed day and an optional local start time', () => {
    expect(pastStartInText('A workshop on 1 Dec 2026.', now)).toContain('was 4 days ago');
    expect(pastStartInText('A workshop on 2026-12-01.', now)).toContain('was 4 days ago');
    expect(pastStartInText('A workshop today at 12:15 am.', now)).toContain('00:15 Beirut time');
    expect(pastStartInText('A workshop today at 12 pm.', now)).toBeUndefined();
    expect(pastStartInText('A workshop on 2 Jan.', now)).toBeUndefined();
    expect(
      pastStartInText('A workshop on 25 Dec.', new Date('2026-06-01T09:00:00Z')),
    ).toBeUndefined();
  });

  it('leaves historical context, alternate dates and non-date answers alone', () => {
    expect(pastStartInText('Last year we met on Dec 1. Plan a new workshop.', now)).toBeUndefined();
    expect(pastStartInText('A workshop on Dec 1 or Dec 6.', now)).toBeUndefined();
    expect(pastStartInText('A workshop on November 31.', now)).toBeUndefined();
    expect(pastStartInText('Dec 1', now, 'What is the date?')).toContain('was 4 days ago');
    expect(pastStartInText('Dec 1', now, 'What is the title?')).toBeUndefined();
  });
});
