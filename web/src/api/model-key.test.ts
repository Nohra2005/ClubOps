import { describe, expect, it } from 'vitest';
import { readModelKey } from './model-key';

describe('readModelKey (C-75)', () => {
  it('reads a pasted key by its last four characters only', () => {
    expect(
      readModelKey({
        source: 'app',
        last4: '1234',
        set_by: 'Synthetic President',
        set_at: '2026-12-04T18:00:00+00:00',
        credit: { limit: 5, usage: 0.25 },
      }),
    ).toEqual({
      source: 'app',
      last4: '1234',
      set_by: 'Synthetic President',
      set_at: '2026-12-04T18:00:00+00:00',
      credit: { limit: 5, usage: 0.25 },
    });
  });
  it('reads the host key and no key', () => {
    expect(readModelKey({ source: 'host', last4: null }).source).toBe('host');
    expect(readModelKey({ source: 'none', last4: 'abcd' }).last4).toBeNull();
  });
  it('refuses an unconfirmed answer or something that looks like a whole key', () => {
    expect(() => readModelKey(null)).toThrow(/could not be confirmed/);
    expect(() => readModelKey({ source: 'mine' })).toThrow(/could not be confirmed/);
    expect(() => readModelKey({ source: 'app', last4: 'sk-or-v1-full-key' })).toThrow(
      /could not be confirmed/,
    );
  });
});
