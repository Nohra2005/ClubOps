import { describe, expect, it } from 'vitest';
import { createWorkspace } from './fixtures';
import { canBatchApprove, canReview, isShared, isUpdate, reviewList } from './review-policy';
import type { ReviewCard } from './types';

const fact = createWorkspace('running-club').review.find((card) => card.type === 'fact')!;

describe('review scope and individual approval boundaries', () => {
  it('does not batch a shared fact disguised as an ordinary fact', () => {
    expect(canBatchApprove(fact)).toBe(true);
    for (const update of [
      { shared: true },
      { type: 'rule' },
      { type: 'merge', op: 'update', updated: true },
      { type: 'merge' },
      { warning: 'Check the source' },
      { outdated: true },
      { op: 'retire' },
      { status: 'approved' },
    ] satisfies Partial<ReviewCard>[])
      expect(canBatchApprove({ ...fact, ...update })).toBe(false);
  });

  it('excludes dated facts with no end date from bulk decisions', () => {
    expect(canBatchApprove({ ...fact, valid_to: null, statement: 'Due December 4.' })).toBe(false);
    expect(canBatchApprove({ ...fact, valid_to: '2026-12-31', statement: 'Due December 4.' })).toBe(
      true,
    );
  });

  it('requires a president for every shared card type, including updates and merges', () => {
    for (const type of ['fact', 'merge', 'rule'] as const) {
      const shared = { ...fact, type, shared: true };
      expect(canReview(shared, true, false)).toBe(false);
      expect(canReview(shared, true, true)).toBe(true);
      expect(canReview(shared, false, true)).toBe(false);
      expect(canReview({ ...shared, status: 'approved' }, true, true)).toBe(false);
    }
    expect(canReview({ ...fact, shared: false }, true, false)).toBe(true);
    expect(isShared({ ...fact, type: 'rule' })).toBe(true);
  });

  it('shows one list with updates of known facts first, in server order otherwise (F-589)', () => {
    const card = (id: string, extra: Partial<ReviewCard> = {}) => ({ ...fact, id, ...extra });
    const update = { type: 'merge', op: 'update', updated: true } as const;
    const list = reviewList([
      card('fact-a'),
      card('update-a', update),
      card('merge-a', { type: 'merge', op: 'merge', updated: false }),
      card('update-b', update),
    ]);
    expect(list.map((c) => c.id)).toEqual(['update-a', 'update-b', 'fact-a', 'merge-a']);
  });

  it('treats an older contradiction card as an update when the server sends no flag', () => {
    expect(isUpdate({ ...fact, op: 'contradiction' })).toBe(true);
    expect(isUpdate({ ...fact, op: 'update' })).toBe(true);
    expect(isUpdate({ ...fact, op: 'merge' })).toBe(false);
    expect(isUpdate(fact)).toBe(false);
  });
});
