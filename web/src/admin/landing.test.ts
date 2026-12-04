import { describe, expect, it, vi } from 'vitest';
import { signInAndLand } from './landing';

describe('signInAndLand choosing a side (J-40)', () => {
  it('asks once, then signs in again with the pick', async () => {
    const assign = vi.fn();
    vi.stubGlobal('window', { location: { assign } });
    const signIn = vi.fn(async (as?: string) =>
      as
        ? { kind: as === 'admin' ? 'admin' : 'member', user: { email: 'a@example.org' } }
        : { kind: 'choose' },
    );
    const choose = vi.fn(async () => 'admin' as const);
    await signInAndLand(signIn, { email: 'a@example.org' }, choose);
    expect(choose).toHaveBeenCalledTimes(1);
    expect(signIn).toHaveBeenLastCalledWith('admin');
    expect(assign).toHaveBeenCalledWith('/admin');
    vi.unstubAllGlobals();
  });
  it('never asks a person who is only one side', async () => {
    const assign = vi.fn();
    vi.stubGlobal('window', { location: { assign } });
    const choose = vi.fn();
    await signInAndLand(async () => ({ kind: 'member' }), { email: 'a@example.org' }, choose);
    expect(choose).not.toHaveBeenCalled();
    expect(assign).toHaveBeenCalledWith('/events');
    vi.unstubAllGlobals();
  });
});
