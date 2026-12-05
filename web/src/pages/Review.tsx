import FactValidity from '../knowledge/FactValidity';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import {
  ArrowRight,
  CalendarPlus,
  Check,
  CheckCheck,
  FileText,
  GitMerge,
  RefreshCw,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import { useApp } from '../AppContext';
import {
  roleLabels,
  type MailDeadline,
  type ReviewCard,
  type ReviewDecision,
  type Role,
  type Source,
} from '../api/types';
import { Linkified } from '../components/Linkified';
import { canBatchApprove, canReview, isShared, isUpdate, reviewList } from '../api/review-policy';
import {
  PageHeading,
  EmptyState,
  ErrorNotice,
  Modal,
  Resource,
  SourceChip,
  StatusBadge,
} from '../components/ui';
import { useAction, useResource } from '../hooks';
import CardLifecyclePreview from '../inbox/CardLifecyclePreview';
import { RuleScopeField, scopeEdit, type RuleScope } from '../knowledge/RuleScope';
import { LimitedTextarea } from '../components/LimitedTextarea';

function ReviewSource({ source }: { source: Source }) {
  return (
    <>
      {source.quote ? (
        <blockquote>
          <Linkified text={source.quote} />
        </blockquote>
      ) : (
        <p className="inline-note">
          No source quote supplied. Check the original source before approving.
        </p>
      )}
      <SourceChip source={source} />
    </>
  );
}
function ReviewItem({
  card,
  reload,
  highlighted,
  scopeChanged,
}: {
  card: ReviewCard;
  reload: () => void;
  highlighted: boolean;
  scopeChanged: (id: string, changed: boolean) => void;
}) {
  const { api, hasFeature, isPresident, notify } = useApp();
  const canEdit = hasFeature('review_approve');
  const action = useAction();
  const ref = useRef<HTMLElement>(null);
  const openedAt = useRef('');
  const [dialog, setDialog] = useState<'edit' | 'reject' | null>(null);
  const [text, setText] = useState(card.statement);
  const [reason, setReason] = useState('');
  const [shared, setShared] = useState(isShared(card));
  const [end, setEnd] = useState(card.valid_to ?? '');
  const [lead, setLead] = useState(
    card.lead_time_days === undefined ? '' : String(card.lead_time_days),
  );
  // F-631: every rule card shows where it will show up, ClubOps' guess picked; unsure (null) must be picked (F-522).
  const askScope = card.applies_to !== undefined && card.op !== 'retire';
  const [scope, setScope] = useState<RuleScope | ''>(card.applies_to ?? '');
  const scopeMissing = askScope && scope === '';
  const scopePicked = askScope ? scopeEdit(scope, card.applies_to) : undefined;
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting) && !openedAt.current)
        openedAt.current = new Date().toISOString();
    });
    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  const scopeChoice = ['fact', 'merge', 'rule'].includes(card.type);
  const updated = isUpdate(card);
  const showEnd = scopeChoice && card.valid_to !== undefined;
  const endChanged = showEnd && end !== (card.valid_to ?? '');
  const showLead = card.lead_time_days !== undefined;
  const leadChanged = showLead && lead !== '' && Number(lead) !== card.lead_time_days;
  const draftChanged =
    endChanged || leadChanged || shared !== isShared(card) || scopePicked !== undefined;
  useEffect(() => {
    scopeChanged(card.id, draftChanged);
  }, [card.id, draftChanged, scopeChanged]);
  async function decide(decision: string) {
    const payload: ReviewDecision = {
      decision,
      opened_at: openedAt.current || new Date().toISOString(),
      decided_at: new Date().toISOString(),
      ...(dialog === 'edit' ? { edited_text: text } : {}),
      ...(reason.trim() ? { reason } : {}),
      ...(scopeChoice && isPresident && !card.shared_locked ? { shared } : {}),
      ...(endChanged ? { valid_to: end } : {}),
      ...(leadChanged ? { lead_time_days: Number(lead) } : {}),
      ...(scopePicked ? { applies_to: scopePicked } : {}),
    };
    const result = await action.run(() => api.decide(card.id, payload));
    if (result.ok) {
      setDialog(null);
      notify(
        result.value.status === 'waiting_second_president'
          ? 'Waiting for a second president. This rule is not approved yet.'
          : decision === 'reject'
            ? 'Proposal rejected.'
            : 'Review decision saved.',
      );
      reload();
    }
  }
  const Icon =
    card.type === 'rule'
      ? ShieldCheck
      : updated
        ? RefreshCw
        : card.type === 'merge'
          ? GitMerge
          : card.type === 'document'
            ? FileText
            : CheckCheck;
  const canDecide = canReview(card, canEdit, isPresident);
  return (
    <article
      className={`review-card${updated ? ' updated' : ''}${highlighted ? ' highlighted' : ''}`}
      ref={ref}
      id={card.id}
    >
      <div className="review-card-heading">
        <span className={`review-icon review-${updated ? 'update' : card.type}`}>
          <Icon size={18} />
        </span>
        <div>
          <span className="tiny-label">
            {card.type === 'rule'
              ? 'Shared rule'
              : card.kind === 'gotcha'
                ? 'Lesson learned'
                : card.kind}
          </span>
          <h3>{card.title}</h3>
          {isShared(card) && <span className="tiny-label">Shared with all AUB clubs</span>}
          {updated && <span className="update-label">Needs review — updated</span>}
        </div>
        <StatusBadge status={card.status} />
      </div>
      {card.applies_to === undefined && card.type !== 'plan' && card.op !== 'retire' && (
        <p className="inline-note">
          If this sets a limit on an event, reject this fact and teach it again as an event rule. A
          rule card lets you choose whether to check it against every event.
        </p>
      )}
      {card.op === 'retire' && (
        <section className="notice warning" aria-label="Retirement">
          <p>
            <strong>This will retire the fact.</strong> If you retire it, ClubOps stops using it. It
            stays in the list marked retired. If you keep it, nothing changes.
          </p>
        </section>
      )}
      {(card.warning || card.outdated || card.unlisted) && (
        <section className="notice warning" aria-label="Source warnings">
          <div>
            {card.warning && <p>{card.warning}</p>}
            {card.outdated && <p>This source may be outdated. Check the current version first.</p>}
            {card.unlisted && (
              <p>
                The sender of this e-mail is not on the OSA list. Check it is genuine before
                approving.
              </p>
            )}
            <p>Review this proposal individually. It is excluded from batch approval.</p>
          </div>
        </section>
      )}
      {updated && card.alternative ? (
        <div className="review-comparison review-update" aria-label="Old fact and its update">
          <div>
            <div className="comparison-heading">Old (in Knowledge now)</div>
            <p>
              <Linkified text={card.alternative.statement} />
            </p>
            <FactValidity validTo={card.alternative.valid_to} text={card.alternative.statement} />
            <ReviewSource source={card.alternative.source} />
          </div>
          <ArrowRight className="update-arrow" size={18} aria-label="replaced by" />
          <div>
            <div className="comparison-heading">New (replaces it once approved)</div>
            <p>
              <Linkified text={card.statement} />
            </p>
            <FactValidity validTo={showEnd ? end || null : card.valid_to} text={card.statement} />
            <ReviewSource source={card.source} />
          </div>
        </div>
      ) : card.alternative ? (
        <div className="review-comparison">
          <div>
            <div className="comparison-heading">Proposed fact</div>
            <p>
              <Linkified text={card.statement} />
            </p>
            <FactValidity validTo={showEnd ? end || null : card.valid_to} text={card.statement} />
            <ReviewSource source={card.source} />
          </div>
          <div>
            <div className="comparison-heading">Already in Knowledge</div>
            <p>
              <Linkified text={card.alternative.statement} />
            </p>
            <FactValidity validTo={card.alternative.valid_to} text={card.alternative.statement} />
            <ReviewSource source={card.alternative.source} />
          </div>
        </div>
      ) : (
        <>
          <p className="review-statement">
            <Linkified text={card.statement} />
          </p>
          <FactValidity validTo={showEnd ? end || null : card.valid_to} text={card.statement} />
          <ReviewSource source={card.source} />
        </>
      )}
      {isShared(card) && (
        <p className="rule-note">
          <ShieldCheck size={13} /> Only a president can approve knowledge shared with all AUB
          clubs.
        </p>
      )}
      {card.why && <p className="inline-note">Why: {card.why}</p>}
      {askScope && (
        <RuleScopeField
          value={scope}
          guessed={card.applies_to ?? null}
          disabled={action.pending || !canDecide}
          onChange={setScope}
        />
      )}
      {showLead && (
        <label className="field">
          <span>Notice period (days)</span>
          <span>
            <input
              type="number"
              min={0}
              max={365}
              value={lead}
              disabled={action.pending || !canDecide}
              onChange={(event) => setLead(event.target.value)}
              aria-label="Notice period in days"
            />
          </span>
          <span className="inline-note">
            How many days ahead the planner must allow for this rule. The choice is saved when you
            confirm a decision.
          </span>
        </label>
      )}
      {showEnd && (
        <label className="field">
          <span>End date</span>
          <span>
            <input
              type="date"
              value={end}
              disabled={action.pending || !canDecide}
              onChange={(event) => setEnd(event.target.value)}
              aria-label="End date"
            />{' '}
            {end ? (
              <button
                type="button"
                className="button small"
                disabled={action.pending || !canDecide}
                onClick={() => setEnd('')}
              >
                No end date
              </button>
            ) : (
              'No end date: this stays in Knowledge until someone retires it.'
            )}
          </span>
          <span className="inline-note">
            After this date ClubOps stops using the fact. The choice is saved when you confirm a
            decision.
          </span>
        </label>
      )}
      {scopeChoice && canDecide && isPresident && (
        <label className="field">
          <span>Knowledge sharing</span>
          <span>
            <input
              type="checkbox"
              role="switch"
              checked={shared}
              disabled={action.pending || card.shared_locked}
              onChange={(event) => {
                setShared(event.target.checked);
              }}
              aria-label="Share with all AUB clubs"
            />{' '}
            Share with all AUB clubs
          </span>
          <span className="inline-note">
            {card.shared_locked
              ? 'A new version stays where the known fact is, so this cannot be changed here.'
              : shared
                ? 'Use for sourced knowledge that applies to every club. Sharing a fact keeps it a fact.'
                : 'Keep this knowledge in your club.'}{' '}
            The choice is saved only when you confirm a decision. Existing shared knowledge stays
            shared.
          </span>
        </label>
      )}
      {card.type === 'plan' ? (
        <div className="review-actions">
          <Link
            className="button small primary"
            to={`/events/${encodeURIComponent(card.event_id!)}`}
          >
            Open the plan →
          </Link>
          <span className="inline-note">Review and approve from the event page.</span>
        </div>
      ) : card.status === 'waiting_second_president' ? (
        <p className="inline-note">
          Your confirmation is recorded. The rule stays unconfirmed until the second president
          responds.
        </p>
      ) : canDecide && card.op === 'retire' ? (
        <div className="review-actions">
          <button
            className="button small primary"
            disabled={action.pending}
            onClick={() => decide('approve')}
          >
            {action.pending ? 'Saving…' : 'Retire this fact'}
          </button>
          <button
            className="button small"
            disabled={action.pending}
            onClick={() => decide('reject')}
          >
            Keep it
          </button>
        </div>
      ) : canDecide ? (
        <div className="review-actions">
          {updated ? (
            <>
              <button
                className="button small primary"
                disabled={action.pending || scopeMissing}
                onClick={() => decide('merge')}
              >
                <RefreshCw size={12} /> Approve update
              </button>
              <button
                className="button small"
                disabled={action.pending || scopeMissing}
                onClick={() => decide('keep_both')}
              >
                Keep both
              </button>
              <button
                className="button small"
                disabled={action.pending}
                onClick={() => setDialog('reject')}
              >
                <X size={12} /> Keep old
              </button>
            </>
          ) : card.type === 'merge' ? (
            <>
              <button
                className="button small primary"
                disabled={action.pending || scopeMissing}
                onClick={() => decide('merge')}
              >
                <GitMerge size={12} /> Merge
              </button>
              <button
                className="button small"
                disabled={action.pending || scopeMissing}
                onClick={() => decide('keep_both')}
              >
                Keep both
              </button>
            </>
          ) : card.type === 'document' ? (
            <>
              <input
                type="file"
                accept=".pdf,.txt"
                aria-label="Upload replacement document"
                ref={file}
                className="sr-only"
                onChange={async (e) => {
                  const upload = e.target.files?.[0];
                  if (!upload) return;
                  const result = await action.run(() => api.upload(upload));
                  if (result.ok) {
                    notify('New version uploaded for verification.');
                    reload();
                  }
                }}
              />
              {isPresident && (
                <button
                  className="button small primary"
                  disabled={action.pending}
                  onClick={() => file.current?.click()}
                >
                  <Upload size={12} /> Upload new version
                </button>
              )}
              <button
                className="button small"
                disabled={action.pending}
                onClick={() => decide('still_valid')}
              >
                Still valid
              </button>
            </>
          ) : (
            <>
              <button
                className="button small primary"
                disabled={action.pending || scopeMissing}
                onClick={() => decide('approve')}
              >
                <Check size={12} />
                {action.pending ? 'Saving…' : 'Approve'}
              </button>
              <button
                className="button small"
                disabled={action.pending || scopeMissing}
                onClick={() => setDialog('edit')}
              >
                Edit then approve
              </button>
              <button
                className="button small danger"
                disabled={action.pending}
                onClick={() => setDialog('reject')}
              >
                <X size={12} /> Reject
              </button>
            </>
          )}
        </div>
      ) : !isPresident && (isShared(card) || card.type === 'rule') && canEdit ? (
        <p className="inline-note">A president needs to review this shared knowledge.</p>
      ) : null}
      <ErrorNotice message={action.error} />
      <Modal
        open={dialog !== null}
        title={
          dialog === 'edit'
            ? 'Edit before approving'
            : updated
              ? 'Keep the old fact?'
              : 'Reject this proposal?'
        }
        onClose={() => setDialog(null)}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            decide(dialog === 'reject' ? 'reject' : 'approve');
          }}
        >
          {dialog === 'edit' ? (
            <label className="field">
              <span>Proposed statement</span>
              <LimitedTextarea
                rows={5}
                value={text}
                onChange={(e) => setText(e.target.value)}
                required
                maxLength={2000}
              />
            </label>
          ) : (
            <label className="field">
              <span>Reason (optional)</span>
              <LimitedTextarea
                rows={4}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                maxLength={2000}
              />
            </label>
          )}
          <div className="form-actions">
            <button className="button primary" disabled={action.pending}>
              {action.pending
                ? 'Saving…'
                : dialog === 'reject'
                  ? updated
                    ? 'Keep old'
                    : 'Reject proposal'
                  : 'Confirm decision'}
            </button>
            <button className="button" type="button" onClick={() => setDialog(null)}>
              Cancel
            </button>
          </div>
          <ErrorNotice message={action.error} />
        </form>
      </Modal>
    </article>
  );
}

/** Calendar tasks read from OSA mail. Like facts, they wait for a person: approving puts exactly this task on the
 * club calendar, because a forward's "From: OSA" line is text anyone can type (D-236). */
function MailDeadlines() {
  const { api, hasFeature, notify } = useApp();
  const canDecide = hasFeature('review_approve');
  const deadlines = useResource(() => api.mailDeadlines(), [api]);
  const action = useAction();
  const waiting = deadlines.value ?? [];
  if (deadlines.error) return <ErrorNotice message={deadlines.error} />;
  if (!waiting.length) return null;
  async function decide(item: MailDeadline, decision: 'approve' | 'reject') {
    const result = await action.run(() => api.decideMailDeadline(item.id, decision));
    if (result.ok)
      notify(
        decision === 'approve'
          ? 'Deadline added to the club calendar.'
          : 'Deadline rejected. Nothing was added to the calendar.',
      );
    deadlines.reload();
  }
  return (
    <section className="review-group" aria-labelledby="mail-deadlines-heading">
      <div className="group-heading">
        <h2 id="mail-deadlines-heading">
          Deadlines from OSA mail
          <span>{waiting.length} waiting</span>
        </h2>
      </div>
      <p className="inline-note">
        Nothing here is on the club calendar yet. Check the e-mail before adding a deadline: the
        sender line of a forward can be typed by hand.
      </p>
      <ErrorNotice message={action.error} />
      {waiting.map((item) => (
        <article
          key={item.id}
          className="review-card"
          id={item.id}
          aria-label={`Deadline: ${item.title}`}
        >
          <div className="review-card-heading">
            <span className="review-icon review-fact">
              <CalendarPlus size={18} />
            </span>
            <div>
              <span className="tiny-label">Calendar task from mail</span>
              <h3>{item.title}</h3>
            </div>
          </div>
          <p>
            Due {item.date} · for {roleLabels[item.owner_role as Role] ?? item.owner_role}
          </p>
          <p className="inline-note">
            From the e-mail &ldquo;{item.mail_subject || item.mail_id}&rdquo;
            {item.forwarded_by ? `, forwarded by ${item.forwarded_by}` : ''}.
          </p>
          {canDecide && (
            <div className="form-actions">
              <button
                className="button primary"
                disabled={action.pending}
                onClick={() => decide(item, 'approve')}
              >
                <Check size={13} /> Add to calendar
              </button>
              <button
                className="button"
                disabled={action.pending}
                onClick={() => decide(item, 'reject')}
              >
                <X size={13} /> Reject
              </button>
            </div>
          )}
        </article>
      ))}
    </section>
  );
}

export default function Review() {
  const { api, hasFeature, refresh, notify } = useApp();
  const canEdit = hasFeature('review_approve');
  const [search] = useSearchParams();
  // F-589: one list. An update of a known fact is marked on its card instead of a separate section.
  const review = useResource(() => api.review('all'), [api]);
  const batch = useAction();
  const [confirmAll, setConfirmAll] = useState(false);
  const [scopeDrafts, setScopeDrafts] = useState<Set<string>>(new Set());
  const batchEligible = (card: ReviewCard) => canBatchApprove(card) && !scopeDrafts.has(card.id);
  const scopeChanged = useCallback(
    (id: string, changed: boolean) =>
      setScopeDrafts((previous) => {
        const next = new Set(previous);
        if (changed) next.add(id);
        else next.delete(id);
        return next;
      }),
    [],
  );
  const groupOpenedAt = useRef(new Date().toISOString());
  const cards = reviewList(review.value ?? []);
  const reload = () => {
    review.reload();
    refresh();
  };
  useEffect(() => {
    if (review.value && search.get('item'))
      document.getElementById(search.get('item')!)?.scrollIntoView({ block: 'center' });
  }, [review.value, search]);
  async function approveGroup(cards: ReviewCard[]) {
    const eligible = cards.filter(batchEligible);
    const result = await batch.run(async () => {
      let count = 0;
      try {
        for (const card of eligible) {
          await api.decide(card.id, {
            decision: 'approve',
            opened_at: groupOpenedAt.current,
            decided_at: new Date().toISOString(),
          });
          count++;
        }
        return count;
      } finally {
        reload();
      }
    });
    if (result.ok)
      notify(`${result.value} facts approved. Only unchanged, unflagged club facts were included.`);
  }
  return (
    <>
      <PageHeading title="Review" />
      <MailDeadlines />
      <CardLifecyclePreview />
      <ErrorNotice message={batch.error} />
      <Resource loading={review.loading} error={review.error} retry={review.reload}>
        {cards.length === 0 ? (
          <EmptyState
            title="Nothing to review."
            description="New lessons and proposed changes will appear here."
          />
        ) : (
          <section className="review-group">
            <div className="group-heading">
              <h2>
                Waiting for review
                <span>
                  {cards.length} {cards.length === 1 ? 'item' : 'items'}
                </span>
              </h2>
              {canEdit && cards.some(batchEligible) && (
                <button
                  className="button"
                  disabled={batch.pending}
                  onClick={() => setConfirmAll(true)}
                >
                  <CheckCheck size={13} /> Approve all facts
                </button>
              )}
            </div>
            <Modal
              open={confirmAll}
              title={`Approve ${cards.filter(batchEligible).length} facts?`}
              onClose={() => setConfirmAll(false)}
            >
              <p>
                These facts become known to the club right away. Only unchanged, unflagged club
                facts are included. Anything that needs a closer look stays here for you to decide.
              </p>
              <div className="form-actions">
                <button
                  className="button primary"
                  disabled={batch.pending}
                  onClick={async () => {
                    await approveGroup(cards);
                    setConfirmAll(false);
                  }}
                >
                  {batch.pending ? 'Approving…' : 'Approve all'}
                </button>
                <button type="button" className="button" onClick={() => setConfirmAll(false)}>
                  Cancel
                </button>
              </div>
            </Modal>
            {cards.map((card) => (
              <ReviewItem
                key={card.id}
                card={card}
                highlighted={search.get('item') === card.id}
                scopeChanged={scopeChanged}
                reload={reload}
              />
            ))}
          </section>
        )}
      </Resource>
    </>
  );
}
