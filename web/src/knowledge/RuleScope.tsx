/** Where a rule shows up (F-631): each option says what it does, so the three never read alike. */
export type RuleScope = 'event' | 'club' | 'both';

export const RULE_SCOPES: { value: RuleScope; label: string }[] = [
  {
    value: 'event',
    label:
      'It can restrict when an event is held or require a form, approval or deadline: check it against every event',
  },
  {
    value: 'both',
    label: 'Good to know, never a task (like the working language): show it as a tip on every plan',
  },
  {
    value: 'club',
    label:
      'About running the club, not events (elections, members, accounts): keep it in Knowledge only',
  },
];

/** The short form shown on a Knowledge rule. */
export const SHOWS_UP: Record<RuleScope, string> = {
  event: 'Checked against every event',
  both: 'A tip on every plan, never a task',
  club: 'Knowledge only, never in plans',
};

/** The label to send: only a pick that differs from the one already saved or guessed. */
export function scopeEdit(picked: RuleScope | '', current: RuleScope | null | undefined) {
  return picked && picked !== current ? picked : undefined;
}

export function RuleScopeField({
  value,
  guessed,
  disabled,
  onChange,
}: {
  value: RuleScope | '';
  /** null: ClubOps wasn't sure, so a person must pick. */
  guessed: RuleScope | null;
  disabled?: boolean;
  onChange: (scope: RuleScope | '') => void;
}) {
  return (
    <label className="field">
      <span>Where should this rule show up?</span>
      <span>
        <select
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value as RuleScope | '')}
          aria-label="Where this rule shows up"
        >
          {guessed === null && <option value="">Pick one</option>}
          {RULE_SCOPES.map((scope) => (
            <option key={scope.value} value={scope.value}>
              {scope.label}
            </option>
          ))}
        </select>
      </span>
      <span className="inline-note">
        {guessed === null ? "ClubOps wasn't sure, so you pick." : 'Change it if it is wrong.'}
      </span>
    </label>
  );
}
