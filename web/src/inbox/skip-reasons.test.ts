import { describe, expect, it } from 'vitest';
import { describeSkip } from './skip-reasons';

describe('Inbox skip wording', () => {
  it.each([
    'wrong_club_tag',
    'unverified_sender',
    'missing_forward_headers',
    'malformed_forward_headers',
    'original_sender_not_osa',
    'empty_forward',
    'already_read',
    'not_osa',
    'missing_headers',
  ])('gives %s a sentence without showing the machine code', (reason) => {
    const { sentence, code } = describeSkip(reason);
    expect(sentence).toMatch(/^[A-Z].*\.$/);
    expect(sentence).not.toContain('_');
    expect(code).toBeUndefined();
  });

  it.each(['synthetic_new_code', 'toString', '__proto__'])(
    'keeps an unknown code (%s) only as a detail',
    (reason) => {
      expect(describeSkip(reason)).toEqual({
        sentence: 'It didn’t pass the free checks.',
        code: reason,
      });
    },
  );
});
