import { Linkified } from './Linkified';
import { useEffect, useId, useRef, type ReactNode } from 'react';
import { originalUrl } from '../api/client';
import { flushSync } from 'react-dom';
import { Link, useLocation } from 'react-router';
import {
  AlertCircle,
  ArrowRight,
  Check,
  CircleHelp,
  FileText,
  Mail,
  MessageSquare,
  NotebookPen,
  RefreshCw,
  X,
} from 'lucide-react';
import type { Origin, Source } from '../api/types';

const statusLabels: Record<string, string> = {
  draft: 'Draft',
  planned: 'Planned',
  approved: 'Approved',
  done: 'Done',
  closed: 'Closed',
  cancelled: 'Cancelled',
  todo: 'To do',
  due_today: 'Due today',
  overdue: 'Overdue',
  needed: 'Needed',
  not_needed: 'Not needed',
  ask_osa: 'Check with OSA',
  uncertain: 'Question',
  current: 'Current',
  may_be_outdated: 'May be outdated',
  retired: 'Retired',
  pending: 'Needs review',
  waiting_second_president: 'Waiting for 2nd president',
};
export function animateChange(change: () => void) {
  if (
    !document.startViewTransition ||
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  ) {
    change();
  } else {
    document.startViewTransition(() => flushSync(change));
  }
}
export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`status status-${status}`}>
      {statusLabels[status] ?? status.replaceAll('_', ' ')}
    </span>
  );
}
const originLabels: Record<Origin, string> = {
  stated: 'You said',
  retrieved: 'From memory',
  computed: 'Calculated',
  inferred: 'Guessed · check this',
  default: 'Default · check this',
  missing: 'Missing',
};
export function OriginTag({ origin }: { origin: Origin }) {
  return <span className={`origin origin-${origin}`}>{originLabels[origin]}</span>;
}
export function SourceChip({ source }: { source: Source }) {
  const location = useLocation();
  const Icon =
    source.kind === 'email'
      ? Mail
      : source.kind === 'note'
        ? MessageSquare
        : source.kind === 'debrief'
          ? NotebookPen
          : FileText;
  return (
    <span>
      <Link
        className="source-chip"
        to={`/knowledge/${encodeURIComponent(source.item_id)}`}
        state={{ source, returnTo: location.pathname + location.search }}
        title={source.quote}
      >
        <Icon size={11} />
        {source.label}
        <ArrowRight size={10} />
      </Link>
      {source.original_id && /^doc-[a-f0-9]+$/.test(source.original_id) && (
        <a href={originalUrl(source.original_id)} className="source-chip" download>
          Original
        </a>
      )}
    </span>
  );
}
export function NotSure({
  ask,
  lookIn,
  explanation,
  compactLinks = false,
}: {
  ask: { who: string; role?: string | null };
  lookIn?: string | null;
  explanation?: string;
  compactLinks?: boolean;
}) {
  return (
    <div className="not-sure">
      <CircleHelp size={21} />
      <div>
        <strong>I don't know this yet.</strong>
        {explanation && explanation !== "I don't know this yet." && (
          <p>
            <Linkified text={explanation} compact={compactLinks} />
          </p>
        )}
        <p>
          <span>Ask</span> {ask.who}
          {ask.role && <small> · {ask.role}</small>}
        </p>
        {lookIn && (
          <p>
            <span>Look in</span> <Linkified text={lookIn} compact={compactLinks} />
          </p>
        )}
      </div>
    </div>
  );
}
export function ErrorNotice({
  message,
  retry,
  retryLabel = 'Try again',
}: {
  message?: string;
  retry?: () => void;
  retryLabel?: string;
}) {
  return message ? (
    <div className="notice error" role="alert">
      <AlertCircle size={17} />
      <div>
        {message}
        {retry && (
          <button className="text-button" onClick={retry}>
            <RefreshCw size={13} /> {retryLabel}
          </button>
        )}
      </div>
    </div>
  ) : null;
}
export function FallbackNotice() {
  return (
    <div className="notice warning" role="status">
      <AlertCircle size={17} />
      <span>Simple version: some checks were skipped. Please review carefully.</span>
    </div>
  );
}
export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-panel">
      <NotebookPen size={26} />
      <h2>{title}</h2>
      {description && <p>{description}</p>}
      {action}
    </div>
  );
}
export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="loading-block" role="status" aria-label="Loading saved information">
      {Array.from({ length: rows }, (_, i) => (
        <div className="skeleton-row" key={i}>
          <div className="skeleton skeleton-icon" />
          <div>
            <div className="skeleton" />
            <div className="skeleton short" />
          </div>
        </div>
      ))}
    </div>
  );
}
export function Resource({
  loading,
  error,
  retry,
  children,
}: {
  loading: boolean;
  error?: string;
  retry: () => void;
  children: ReactNode;
}) {
  return loading ? (
    <Loading />
  ) : error ? (
    <ErrorNotice message={error} retry={retry} />
  ) : (
    <>{children}</>
  );
}
export function FilterTabs<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string; count?: number }[];
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div className="filter-tabs" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          aria-pressed={value === option.value}
          className={value === option.value ? 'selected' : ''}
          onClick={() => {
            if (option.value === value) return;
            animateChange(() => onChange(option.value));
          }}
        >
          {option.label}
          {option.count !== undefined && <span>{option.count}</span>}
        </button>
      ))}
    </div>
  );
}
export function Modal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const element = dialog.current;
    if (open && !element?.open) element?.showModal();
    if (!open && element?.open) element.close();
    return () => {
      if (element?.open) element.close();
    };
  }, [open]);
  return (
    <dialog
      ref={dialog}
      className="modal"
      aria-labelledby={id}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          const rect = event.currentTarget.getBoundingClientRect();
          if (
            event.clientX < rect.left ||
            event.clientX > rect.right ||
            event.clientY < rect.top ||
            event.clientY > rect.bottom
          )
            onClose();
        }
      }}
    >
      <div className="modal-heading">
        <h2 id={id}>{title}</h2>
        <button className="icon-button" aria-label="Close dialog" onClick={onClose}>
          <X size={19} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function ApproveBar({
  title,
  description,
  approvedBy,
  pending,
  blocked,
  onApprove,
  onChanges,
  repeatWeeks,
  onRepeatWeeks,
}: {
  title: string;
  description: string;
  approvedBy?: string;
  pending?: boolean;
  /** Approve stays off while the proposal is incomplete (D-276). */
  blocked?: boolean;
  onApprove?: () => void;
  onChanges?: () => void;
  /** A weekly run: how many more weeks to approve with this one (each week becomes its own event). */
  repeatWeeks?: number;
  onRepeatWeeks?: (weeks: number) => void;
}) {
  return (
    <div className={`approve-bar${approvedBy ? ' is-approved' : ''}`}>
      <div className="approve-icon">
        <Check size={18} />
      </div>
      <div>
        <strong>{approvedBy ? `Approved by ${approvedBy}` : title}</strong>
        <p>{description}</p>
      </div>
      {!approvedBy && (
        <div className="approve-actions">
          {onRepeatWeeks && (
            <select
              aria-label="Repeat weekly"
              value={repeatWeeks ?? 0}
              onChange={(e) => onRepeatWeeks(Number(e.target.value))}
              disabled={pending}
            >
              <option value={0}>This event only</option>
              {[4, 8, 12].map((weeks) => (
                <option key={weeks} value={weeks}>
                  Repeat weekly, {weeks} more weeks
                </option>
              ))}
            </select>
          )}
          {onChanges && (
            <button className="button" onClick={onChanges} disabled={pending}>
              Request changes
            </button>
          )}
          {onApprove && (
            <button className="button primary" onClick={onApprove} disabled={pending || blocked}>
              <Check size={15} />
              {pending ? 'Approving…' : 'Approve plan'}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export function PageHeading({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action && <div className="heading-action">{action}</div>}
    </div>
  );
}
