import { describe, expect, it } from 'vitest';
import { RULE_SCOPES, scopeEdit } from './RuleScope';

describe('rule scope labels (F-631)', () => {
  it('names each effect once, so the three options never read alike', () => {
    const labels = RULE_SCOPES.map((scope) => scope.label);
    expect(RULE_SCOPES.map((scope) => scope.value).sort()).toEqual(['both', 'club', 'event']);
    expect(labels.filter((label) => label.includes('every event'))).toHaveLength(1);
    expect(labels.filter((label) => label.includes('tip'))).toHaveLength(1);
    expect(labels.filter((label) => label.includes('Knowledge only'))).toHaveLength(1);
  });

  it('sends a label only when the person changed ClubOps guess or picked one it was unsure of', () => {
    expect(scopeEdit('event', 'event')).toBeUndefined();
    expect(scopeEdit('both', 'event')).toBe('both');
    expect(scopeEdit('', null)).toBeUndefined();
    expect(scopeEdit('club', null)).toBe('club');
  });
});
