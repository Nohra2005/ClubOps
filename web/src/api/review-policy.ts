import { needsEndDateCheck } from '../knowledge/FactValidity';
import type { ReviewCard } from './types';

/** Older demo/API cards used type=rule before the shared field existed. */
export function isShared(card: ReviewCard) {
  return card.shared ?? card.type === 'rule';
}

export function canReview(card: ReviewCard, canEdit: boolean, isPresident: boolean) {
  return (
    canEdit &&
    card.status === 'pending' &&
    (!(isShared(card) || card.type === 'rule') || isPresident)
  );
}

/** Shared, disputed and flagged proposals always need an individual review. */
export function canBatchApprove(card: ReviewCard) {
  return (
    card.type === 'fact' &&
    card.status === 'pending' &&
    !isShared(card) &&
    !card.warning &&
    !card.outdated &&
    !card.unlisted &&
    !needsEndDateCheck(card.valid_to, card.statement) &&
    card.op !== 'retire'
  );
}

/** A card whose approval replaces a fact the club already has (F-589). */
export function isUpdate(card: ReviewCard) {
  return card.updated ?? (card.op === 'update' || card.op === 'contradiction');
}

/** One Review list (F-589): updates of known facts first, everything else in the server's order. */
export function reviewList(cards: ReviewCard[]) {
  return [...cards.filter(isUpdate), ...cards.filter((card) => !isUpdate(card))];
}
