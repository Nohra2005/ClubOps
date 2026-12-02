import { formatDate } from '../lib';
import { AlertTriangle } from 'lucide-react';
import { useId, useState } from 'react';

/** A reminder to check the source, never an inferred expiry or university rule. */
export function needsEndDateCheck(validTo: string | null | undefined, text: string) {
  return (
    validTo === null &&
    /\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)|this (?:term|semester)|(?:fall|spring|summer|winter) (?:term|semester|20\d{2}))\b/i.test(
      text,
    )
  );
}

export function FactEndDateWarning({ validTo, text }: { validTo?: string | null; text: string }) {
  const [open, setOpen] = useState(false);
  const warningId = useId();
  if (!needsEndDateCheck(validTo, text)) return null;
  return (
    <span
      className="validity-warning"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={(event) => {
        if (!event.currentTarget.contains(document.activeElement)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape') setOpen(false);
      }}
    >
      <button
        type="button"
        className="validity-warning-trigger"
        aria-label="End date warning"
        aria-expanded={open}
        aria-describedby={open ? warningId : undefined}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onBlur={(event) => {
          const container = event.currentTarget.parentElement;
          if (!container?.contains(event.relatedTarget) && !container?.matches(':hover'))
            setOpen(false);
        }}
      >
        <AlertTriangle size={16} aria-hidden="true" />
      </button>
      <span
        id={warningId}
        role="tooltip"
        aria-hidden={!open}
        className={`validity-warning-popup${open ? ' is-open' : ''}`}
      >
        This text mentions a date or term but has no end date. Check the source and confirm whether
        an end date is needed.
      </span>
    </span>
  );
}

export default function FactValidity({
  validTo,
  text,
  showWarning = true,
}: {
  validTo?: string | null;
  text: string;
  showWarning?: boolean;
}) {
  return (
    <div className="fact-validity">
      <p className="inline-note">
        {validTo === undefined ? (
          'End date unavailable on this server'
        ) : validTo === null ? (
          'No end date'
        ) : (
          <>
            Valid until <time dateTime={validTo}>{formatDate(validTo, true)}</time>
          </>
        )}
      </p>
      {showWarning && <FactEndDateWarning validTo={validTo} text={text} />}
    </div>
  );
}
