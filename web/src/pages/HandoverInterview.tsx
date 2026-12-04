import { useEffect, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router';
import { ArrowLeft, Check } from 'lucide-react';
import { useApp } from '../AppContext';
import { ApiError } from '../api/errors';
import { isUnconfirmedMutation } from '../api/errors';
import { roleLabels, type Role } from '../api/types';
import { AiActivity } from '../components/AiActivity';
import { LimitedTextarea } from '../components/LimitedTextarea';
import { EmptyState, ErrorNotice, PageHeading, Resource, SourceChip } from '../components/ui';
import { useAction, useResource } from '../hooks';
import {
  interviewDraftKey,
  isInterviewRole,
  questionFingerprint,
  readDraft,
  type HandoverInterview,
  type InterviewDraft,
  type InterviewSubmission,
} from '../handover/interview';
import { openInvite } from '../handover/invites';

function draftFromTab(key: string, record: HandoverInterview) {
  try {
    return readDraft(sessionStorage.getItem(key), record);
  } catch {
    return readDraft(null, record);
  }
}

function RoundForm({
  record,
  onChange,
}: {
  record: HandoverInterview;
  onChange: (next: HandoverInterview) => void;
}) {
  const { api, me, refresh } = useApp();
  const key = interviewDraftKey(api.mode, me.club.id, me.user.member_id, record);
  const [draft, setDraft] = useState<InterviewDraft>(() => draftFromTab(key, record));
  const [draftSaved, setDraftSaved] = useState<boolean | null>(null);
  const [uncertain, setUncertain] = useState(Boolean(draft.pending));
  const [busy, setBusy] = useState<'send' | 'check' | 'prepare'>();
  const [note, setNote] = useState('');
  const action = useAction();
  const canAnswer = record.outgoing.member_id === me.user.member_id;
  const answered = record.questions.filter((q) => draft.answers[q.id]?.text.trim()).length;
  const save = (next: InterviewDraft) => {
    setDraft(next);
    try {
      sessionStorage.setItem(key, JSON.stringify(next));
      setDraftSaved(true);
    } catch {
      setDraftSaved(false);
    }
  };
  const confirmed = (next: HandoverInterview, batch: InterviewSubmission) => {
    if (next.id !== record.id || !next.received_submissions.includes(batch.id))
      throw new ApiError('Sending was not confirmed. Your answers are still here.', 502);
    try {
      sessionStorage.removeItem(key);
    } catch {
      /* The next round uses a different scoped draft. */
    }
    refresh();
    onChange(next);
  };
  async function checkSaved() {
    setBusy('check');
    setNote('');
    const result = await action.run(async () => {
      const next = await api.handoverInterview(record.role, me.club.id, record.outgoing.member_id);
      if (!next || next.id !== record.id)
        throw new ApiError(
          'This saved handover could not be confirmed. Keep your answers here.',
          502,
        );
      if (draft.pending && next.received_submissions.includes(draft.pending.id))
        confirmed(next, draft.pending);
      else if (
        next.round !== (draft.pending?.round ?? record.round) ||
        next.revision !== (draft.pending?.revision ?? record.revision)
      )
        throw new ApiError(
          'The saved handover changed. Your draft is kept here; ask the president before resending.',
          409,
        );
      else {
        setUncertain(false);
        setNote('Your draft is kept. You can try sending the same answers again.');
      }
      return next;
    });
    if (!result.ok) setUncertain(true);
    setBusy(undefined);
  }
  return (
    <form
      className="interview-form"
      aria-label="Handover answers"
      onSubmit={async (event) => {
        event.preventDefault();
        if (!canAnswer || uncertain || action.pending || record.questions.length === 0) return;
        const batch = draft.pending ?? {
          id: crypto.randomUUID(),
          interview_id: record.id,
          round: record.round,
          revision: record.revision,
          answers: record.questions.map((q) => ({
            question_id: q.id,
            text: draft.answers[q.id]?.text ?? '',
          })),
        };
        save({ ...draft, pending: batch });
        setBusy('send');
        setNote('');
        let unknown = true;
        const result = await action.run(async () => {
          try {
            const next = await api.sendHandover(record.role, me.club.id, batch);
            confirmed(next, batch);
          } catch (error) {
            unknown = isUnconfirmedMutation(error);
            throw error;
          }
        });
        if (!result.ok) {
          // A read-back must precede reuse of the same idempotent mock submission after an unknown response.
          setUncertain(unknown);
          if (!unknown) save({ answers: draft.answers });
        }
        setBusy(undefined);
      }}
    >
      {record.preparation !== 'full' && (
        <section className="interview-fallback" aria-label="Question preparation notice">
          <strong>We couldn't prepare the full interview.</strong>
          <p>Questions came from a simple check, not the full interview.</p>
          {record.preparation === 'cost_limit' ? (
            <p>The cost limit was reached. You can still answer the questions below.</p>
          ) : (
            <>
              <button
                type="button"
                className="text-button"
                disabled={action.pending || answered > 0 || Boolean(draft.pending)}
                onClick={async () => {
                  setBusy('prepare');
                  const result = await action.run(() =>
                    api.startHandover(record.role, record.outgoing.member_id, me.club.id, true),
                  );
                  if (result.ok) onChange(result.value);
                  setBusy(undefined);
                }}
              >
                Try again
              </button>
              {answered > 0 && (
                <p>Send your current answers before preparing different questions.</p>
              )}
            </>
          )}
        </section>
      )}
      <ol className="interview-questions">
        {record.questions.map((question, i) => (
          <li
            className={`interview-question panel${canAnswer ? '' : ' is-locked'}`}
            key={question.id}
          >
            <div className="interview-question-heading">
              <span aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
              <h2>
                {canAnswer ? (
                  <label htmlFor={`answer-${question.id}`}>{question.text}</label>
                ) : (
                  question.text
                )}
              </h2>
            </div>
            <p className="interview-why">Why we ask: {question.why}</p>
            <div className="interview-sources">
              {question.sources.length ? (
                question.sources.map((source) => (
                  <SourceChip key={source.item_id} source={source} />
                ))
              ) : (
                <span className="inline-note">Not covered yet</span>
              )}
            </div>
            {canAnswer && (
              <div className="field">
                <LimitedTextarea
                  id={`answer-${question.id}`}
                  aria-label={question.text}
                  aria-describedby={`optional-${question.id}`}
                  rows={4}
                  maxLength={1500} // the server's limit for one answer
                  value={draft.answers[question.id]?.text ?? ''}
                  disabled={action.pending || Boolean(draft.pending)}
                  placeholder="What would you like the next officer to know?"
                  onChange={(event) =>
                    save({
                      answers: {
                        ...draft.answers,
                        [question.id]: {
                          question: questionFingerprint(question),
                          text: event.target.value,
                        },
                      },
                    })
                  }
                />
                <small id={`optional-${question.id}`}>Optional — leave blank to skip.</small>
              </div>
            )}
          </li>
        ))}
      </ol>
      {record.questions.length === 0 && (
        <EmptyState
          title="No questions to answer yet."
          description="Question preparation did not produce a question. Nothing has been sent."
        />
      )}
      {action.pending && (
        <AiActivity
          label={
            busy === 'send'
              ? 'Sending your answers for review…'
              : busy === 'prepare'
                ? 'Preparing the interview questions…'
                : 'Checking the saved handover…'
          }
        />
      )}
      <ErrorNotice message={action.error} />
      {uncertain && (
        <div className="notice warning" role="status">
          <div>
            <strong>Your answers are kept here.</strong>
            <p>They may already have been received. Check the saved status before trying again.</p>
            <button className="button" type="button" disabled={action.pending} onClick={checkSaved}>
              Check saved status
            </button>
          </div>
        </div>
      )}
      {note && (
        <p role="status" className="inline-note">
          {note}
        </p>
      )}
      {canAnswer && record.questions.length > 0 && (
        <footer className="interview-submit">
          <div>
            <strong>
              {answered} of {record.questions.length} answered
            </strong>
            <p>
              {record.questions.length - answered} left blank. Skipped questions stay open for the
              next officer.
            </p>
            <small role={draftSaved === false ? 'status' : undefined}>
              {draftSaved === false
                ? 'Draft could not be saved in this tab. Keep this page open.'
                : draftSaved || answered > 0 || Boolean(draft.pending)
                  ? 'Unsent draft kept in this tab.'
                  : 'Nothing is sent until you press Send answers.'}
            </small>
          </div>
          <button className="button primary" disabled={action.pending || uncertain}>
            {action.pending && busy === 'send'
              ? 'Sending…'
              : draft.pending
                ? 'Try again'
                : 'Send answers'}
          </button>
        </footer>
      )}
    </form>
  );
}

/** Hand over: invite the successor; the role changes hands when they sign in with that account (D-405). Live
 *  app only. An invitation accepted before D-405 still shows Leave. */
function HandOver({ record }: { record: HandoverInterview }) {
  const { api, me } = useApp();
  const action = useAction();
  const invites = useResource(() => api.handoverInvites(), [api.mode, record.id, record.revision]);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [sentLink, setSentLink] = useState<string | null>(null);
  if (api.mode !== 'http') return null;
  const allowed = me.role === 'president' || record.outgoing.member_id === me.user.member_id;
  if (record.successor)
    return (
      <section className="panel interview-done">
        <h2>Handed over</h2>
        <p>
          {record.successor.name} ({record.successor.email}) now holds this role. The answers sent
          stay in Review and the role reference.
        </p>
      </section>
    );
  if (!allowed) return null;
  const own = record.outgoing.member_id === me.user.member_id;
  const open = openInvite(invites.value ?? [], record.role);
  if (open?.status === 'accepted')
    return (
      <section className="panel" aria-label="Leave" role="status">
        <h2>{open.name} accepted</h2>
        <p>
          {open.name} ({open.email}) accepted to become {open.role_name}. You may leave now.
          {own
            ? ' Leaving gives them the role and signs you out.'
            : ' Leaving gives them the role and signs the outgoing officer out.'}
        </p>
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button
            type="button"
            className="button primary"
            disabled={action.pending}
            onClick={async () => {
              const result = await action.run(() => api.leaveInvite(open.invite_id));
              if (!result.ok) return;
              if (result.value.sessionEnded) window.location.assign('/login');
              else window.location.reload();
            }}
          >
            {action.pending ? 'Leaving…' : own ? 'Leave' : `Hand over to ${open.name}`}
          </button>
        </div>
      </section>
    );
  if (open?.status === 'pending')
    return (
      <section className="panel" aria-label="Invitation sent">
        <h2>Invitation sent</h2>
        <p>
          Waiting for {open.name} ({open.email}) to sign in. {roleLabels[record.role]} stays with{' '}
          {own ? 'you' : record.outgoing.name} until then. When they sign in with that Google
          account, the role is theirs and {own ? 'you are' : `${record.outgoing.name} is`} signed
          out.
        </p>
        {sentLink && (
          <p className="inline-note" role="status">
            The e-mail could not be sent, so send it yourself. Send {open.name} this link:{' '}
            <code>{sentLink}</code>
          </p>
        )}
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={invites.reload}>
            Check again
          </button>
          <button
            type="button"
            className="text-button"
            disabled={action.pending}
            onClick={async () => {
              const result = await action.run(() => api.cancelInvite(open.invite_id));
              if (result.ok) {
                setSentLink(null);
                invites.reload();
              }
            }}
          >
            Cancel invitation
          </button>
        </div>
      </section>
    );
  return (
    <section className="panel" aria-label="Hand over">
      <h2>Hand over</h2>
      <p>
        Name who takes over {roleLabels[record.role]}. They get an e-mail invitation, and may
        already be on the cabinet (their old seat is then left vacant). The role changes hands when
        they sign in with that Google account, so a mistyped address cannot take it. Answers you
        already sent are kept; unanswered questions stay open for the next officer.
      </p>
      <div className="turnover-dates">
        <label className="field">
          <span>Successor name</span>
          <input maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="field">
          <span>Successor Google email</span>
          <input
            type="email"
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
      </div>
      <ErrorNotice message={action.error} />
      <div className="form-actions">
        <button
          type="button"
          className="button primary"
          disabled={!name.trim() || !email.trim() || action.pending}
          onClick={async () => {
            const result = await action.run(() =>
              api.inviteSuccessor(record.role, record.id, name.trim(), email.trim()),
            );
            if (!result.ok) return;
            setSentLink(result.value.link);
            invites.reload();
          }}
        >
          {action.pending ? 'Sending…' : `Invite ${name.trim() || 'successor'}`}
        </button>
      </div>
    </section>
  );
}

function InterviewFlow({ initial }: { initial: HandoverInterview }) {
  const { me } = useApp();
  const [record, setRecord] = useState(initial);
  const canAnswer = record.outgoing.member_id === me.user.member_id;
  const heading = useRef<HTMLHeadingElement>(null);
  const previousRevision = useRef(record.revision);
  useEffect(() => {
    if (previousRevision.current === record.revision) return;
    previousRevision.current = record.revision;
    heading.current?.focus();
    heading.current?.scrollIntoView({
      block: 'start',
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    });
  }, [record.revision]);
  return (
    <div className="interview-page">
      <Link
        className="back-link"
        to={me.role === 'president' ? '/settings/turnover' : `/handover?role=${record.role}`}
      >
        <ArrowLeft size={14} />
        {me.role === 'president' ? 'Cabinet turnover' : 'Role reference'}
      </Link>
      <div className="interview-heading">
        <p className="eyebrow">
          {record.outgoing.name} · {me.club.name}
        </p>
        <h1 ref={heading} tabIndex={-1}>
          Handover: {roleLabels[record.role]}
        </h1>
        {record.status !== 'done' && (
          <p>
            {canAnswer
              ? 'Please answer the questions below to the best of your ability to help the next cabinet.'
              : `Only ${record.outgoing.name} can answer these questions.`}
          </p>
        )}
      </div>
      {record.last_submission_id && (
        <div className="interview-receipt" role="status">
          <Check size={19} />
          <div>
            <strong>
              Thanks. {record.last_sent_count} {record.last_sent_count === 1 ? 'answer' : 'answers'}{' '}
              sent.
            </strong>
            <p>Your answers go to the president to approve.</p>
          </div>
        </div>
      )}
      {record.status === 'done' ? (
        <>
          <section className="interview-done">
            <h2>All done</h2>
            <p>
              {record.answered_count
                ? `${record.answered_count} ${record.answered_count === 1 ? 'answer' : 'answers'} sent for review. They become club knowledge only after approval.`
                : 'No answers were sent. You can leave these questions for the next officer.'}
            </p>
            {record.sent_answers && record.sent_answers.length > 0 && (
              <ol className="interview-questions" aria-label="Sent answers">
                {record.sent_answers.map((a, i) => (
                  <li className="interview-question panel is-locked" key={a.question}>
                    <div className="interview-question-heading">
                      <span aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
                      <h3>{a.question}</h3>
                    </div>
                    <p className="interview-answer">{a.answer}</p>
                  </li>
                ))}
              </ol>
            )}
            {record.open_questions.length > 0 && (
              <p>
                {record.open_questions.length} skipped{' '}
                {record.open_questions.length === 1 ? 'question remains' : 'questions remain'} open.
                {record.outgoing.member_id === me.user.member_id && ' You can answer them below.'}
              </p>
            )}
            <div className="form-actions">
              <Link className="button primary" to={`/handover?role=${record.role}`}>
                Read the role reference
              </Link>
            </div>
          </section>
          {record.outgoing.member_id === me.user.member_id && record.questions.length > 0 && (
            <RoundForm
              key={`${record.id}:${record.round}:${record.revision}`}
              record={record}
              onChange={setRecord}
            />
          )}
        </>
      ) : (
        <>
          {record.round > 1 && (
            <p className="interview-round">
              Follow-up round {record.round} of 3 · {record.questions.length}{' '}
              {record.questions.length === 1 ? 'question' : 'questions'}
            </p>
          )}
          <RoundForm
            key={`${record.id}:${record.round}:${record.revision}`}
            record={record}
            onChange={setRecord}
          />
        </>
      )}
      <HandOver record={record} />
    </div>
  );
}

function LoadInterview({ role }: { role: Role }) {
  const { api, me } = useApp();
  const [search] = useSearchParams();
  const member = search.get('member') ?? undefined;
  const interview = useResource(
    () => api.handoverInterview(role, me.club.id, member),
    [api, me.club.id, role, member],
  );
  return (
    <Resource loading={interview.loading} error={interview.error} retry={interview.reload}>
      {interview.value ? (
        <InterviewFlow key={interview.value.id} initial={interview.value} />
      ) : (
        !interview.loading &&
        !interview.error && (
          <>
            <PageHeading title={`Handover: ${roleLabels[role]}`} />
            <EmptyState
              title="This handover has not started."
              description="The president starts it from Cabinet turnover."
              action={
                <Link
                  className="button"
                  to={me.role === 'president' ? '/settings/turnover' : '/handover'}
                >
                  {me.role === 'president' ? 'Cabinet turnover' : 'Read the role reference'}
                </Link>
              }
            />
          </>
        )
      )}
    </Resource>
  );
}

export default function HandoverInterviewPage() {
  const { role } = useParams();
  const { me } = useApp();
  if (!isInterviewRole(role))
    return (
      <EmptyState
        title="Handover not found."
        action={<Link to="/handover">Read the role reference</Link>}
      />
    );
  if (me.role === 'adviser')
    return (
      <>
        <PageHeading title={`Handover: ${roleLabels[role]}`} />
        <EmptyState
          title={
            me.role === 'adviser'
              ? 'These answers belong to the outgoing officer.'
              : 'Interviews are not available for this club yet.'
          }
          description="Your approved role reference is still available."
          action={
            <Link className="button" to={`/handover?role=${role}`}>
              Read the role reference
            </Link>
          }
        />
      </>
    );
  return <LoadInterview key={`${me.club.id}:${me.user.member_id}:${role}`} role={role} />;
}
