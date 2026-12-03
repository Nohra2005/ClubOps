import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { useApp } from '../AppContext';
import { roleLabels, roles, type EventSummary, type Member } from '../api/types';
import { ErrorNotice, Modal, PageHeading, Resource } from '../components/ui';
import { useAction, useResource } from '../hooks';
import { formatDate } from '../lib';
import { localDate, type TurnoverAction } from '../turnover/model';
import { activationToken } from '../turnover/http';

import PrepareTerm from '../turnover/PrepareTerm';
import Roster from '../turnover/Roster';
import StartHandovers from '../handover/StartHandovers';

const cabinetRoles = roles.filter((role) => role !== 'adviser');

function WorkToCarry({
  events,
}: {
  events: { value?: EventSummary[]; loading: boolean; error?: string; reload: () => void };
}) {
  const { me } = useApp();
  const open = events.value?.filter(
    (event) => !['done', 'closed', 'cancelled'].includes(event.status),
  );
  return (
    <section className="panel" aria-label="Work to carry forward">
      <h2>Work to carry forward</h2>
      <Resource loading={events.loading} error={events.error} retry={events.reload}>
        {open?.length === 0 && <p>No active events.</p>}
        <ul className="turnover-work">
          {open?.map((event) => (
            <li key={event.event_id}>
              <Link to={`/events/${encodeURIComponent(event.event_id)}`}>
                {event.title} ? {event.start ? formatDate(event.start) : 'Day not set'}
              </Link>
              <span>
                {Math.max(0, event.task_count - event.tasks_done)} unfinished tasks
                {event.overdue_tasks > 0 ? `, ${event.overdue_tasks} overdue` : ''}
              </span>
            </li>
          ))}
        </ul>
      </Resource>
      <p>
        Tasks keep their assigned roles.{' '}
        <Link to="/review">{me.counts.review} items await review.</Link>
      </p>
      <p>
        Approved knowledge keeps its sources and expiry dates.{' '}
        <Link to="/handover">Read the role references</Link>.
      </p>
    </section>
  );
}

function ActivationHandoverWarning() {
  const { api } = useApp();
  const interviews = useResource(() => api.handoverInterviews(), [api]);
  const pending = interviews.value?.filter((item) => item.status === 'questions');
  return (
    <div className="notice warning" role="status">
      <div>
        <strong>Check outgoing handovers before activating.</strong>
        <p>Officers who leave lose access immediately and cannot finish their handovers.</p>
        {interviews.loading ? (
          <p>Checking unanswered handovers?</p>
        ) : interviews.error ? (
          <p>
            Unanswered handovers could not be checked. Close this dialog and check them before
            activating.
          </p>
        ) : pending?.length ? (
          <p>Still waiting for: {pending.map((item) => item.outgoing.name).join(', ')}.</p>
        ) : (
          <p>No unanswered handovers found.</p>
        )}
      </div>
    </div>
  );
}

function TurnoverFlow() {
  const { api, refresh } = useApp();
  const live = api.mode === 'http';
  const state = useResource(() => api.turnover(), [api]);
  const events = useResource(() => api.events(), [api]);
  const clubRoles = useResource(
    () => (live ? api.clubRoles() : Promise.resolve(undefined)),
    [api, live],
  );
  const roleChoices = clubRoles.value?.roles.map((role) => ({
    key: role.key,
    name: role.name,
    role: role.task_label,
  }));
  const action = useAction();
  // One idempotency token per opened activation dialog: a retry after a lost reply repeats the same request.
  const token = useRef('');
  const [editing, setEditing] = useState(false);
  const [starting, setStarting] = useState(false);
  const [checked, setChecked] = useState(false);
  const [confirm, setConfirm] = useState<'activate' | 'cancel' | null>(null);
  const [confirmation, setConfirmation] = useState('');
  const value = state.value;
  const draft = value?.draft;
  const today = value?.today ?? localDate();
  const activationOpen =
    draft?.activation_open ?? (!!draft && today >= draft.start_date && today <= draft.end_date);
  async function change(next: TurnoverAction) {
    const result = await action.run(() => api.changeTurnover(next));
    if (result.ok) {
      if (result.value.session_ended) {
        // The server ended this session: the president's own place in the cabinet changed.
        window.location.assign('/login');
        return;
      }
      setEditing(false);
      setStarting(false);
      setChecked(false);
      setConfirm(null);
      setConfirmation('');
      state.reload();
      if (next.kind === 'activate') refresh();
    }
  }
  return (
    <div className="turnover-flow">
      <p className="inline-note">
        {live
          ? 'Saved on the server. Nothing changes until you activate; no invitations are sent.'
          : 'Demo: saves in this browser; no invitations are sent.'}
      </p>
      <Resource loading={state.loading} error={state.error} retry={state.reload}>
        {value && (
          <>
            {value.active && (
              <section className="panel">
                <h2>Active term: {value.active.label}</h2>
                <p>
                  {formatDate(value.active.start_date, true)} –{' '}
                  {formatDate(value.active.end_date, true)}
                </p>
                <Roster members={value.active.members} />
                <div className="form-actions">
                  <Link className="button primary" to="/events">
                    Open workspace
                  </Link>
                  <Link className="button" to="/settings#cabinet">
                    View cabinet
                  </Link>
                </div>
                <details>
                  <summary>Previous cabinet</summary>
                  <Roster members={value.active.previous_members} />
                </details>
              </section>
            )}
            {!draft && value.active && !starting ? (
              <button className="button" onClick={() => setStarting(true)}>
                Prepare next turnover
              </button>
            ) : !draft || editing ? (
              <Resource
                loading={clubRoles.loading}
                error={clubRoles.error}
                retry={clubRoles.reload}
              >
                <PrepareTerm
                  key={`${draft?.id ?? 'next'}:${value.revision}`}
                  initial={draft ?? undefined}
                  pending={action.pending}
                  roleChoices={roleChoices}
                  save={(input) =>
                    void change({ kind: 'save', revision: value.revision, input, id: draft?.id })
                  }
                />
              </Resource>
            ) : (
              <>
                <section className="panel">
                  <div className="panel-header">
                    <h2>{draft.label}</h2>
                    <span>{draft.phase === 'ready' ? 'Ready to activate' : 'Draft'}</span>
                  </div>
                  <p>
                    {formatDate(draft.start_date, true)} – {formatDate(draft.end_date, true)}
                  </p>
                  <h3>Incoming cabinet</h3>
                  <Roster members={draft.officers} />
                  <p>
                    Unassigned roles:{' '}
                    {(roleChoices
                      ? roleChoices
                          .filter(
                            (role) =>
                              !draft.officers.some((officer) => officer.role_key === role.key),
                          )
                          .map((role) => role.name)
                      : cabinetRoles
                          .filter(
                            (role) => !draft.officers.some((officer) => officer.role === role),
                          )
                          .map((role) => roleLabels[role])
                    ).join(', ') || 'None'}
                    .
                  </p>
                  <p className="inline-note">Current advisers stay on the cabinet.</p>
                  <div className="form-actions">
                    <button
                      className="button"
                      disabled={action.pending}
                      onClick={() => {
                        setEditing(true);
                        action.clearError();
                      }}
                    >
                      Edit draft
                    </button>
                    <button
                      className="text-button"
                      disabled={action.pending}
                      onClick={() => setConfirm('cancel')}
                    >
                      Cancel turnover
                    </button>
                  </div>
                </section>
                <StartHandovers termId={draft.id} />
                <WorkToCarry events={events} />
                <section className="panel">
                  <h2>
                    {draft.phase === 'ready' ? 'Activate the next cabinet' : 'Review the handover'}
                  </h2>
                  {draft.phase === 'draft' ? (
                    <>
                      {draft.review_outdated && (
                        <p role="status">
                          The cabinet or its roles changed after your review. Review the draft
                          again.
                        </p>
                      )}
                      <label className="check-line">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(event) => setChecked(event.target.checked)}
                        />
                        I reviewed the incoming cabinet, vacancies and outstanding work.
                      </label>
                      <button
                        className="button primary"
                        disabled={!checked || action.pending || events.loading || !!events.error}
                        onClick={() =>
                          void change({ kind: 'review', revision: value.revision, id: draft.id })
                        }
                      >
                        Mark ready
                      </button>
                    </>
                  ) : (
                    <>
                      <p>
                        Activation replaces the current officers and keeps a record of their
                        cabinet. Work and knowledge carry forward.
                      </p>
                      {!activationOpen && (
                        <p role="status">
                          Activate between {formatDate(draft.start_date, true)} and{' '}
                          {formatDate(draft.end_date, true)}. Dates do not activate a term
                          automatically.
                        </p>
                      )}
                      <button
                        className="button primary"
                        disabled={
                          action.pending || events.loading || !!events.error || !activationOpen
                        }
                        onClick={() => {
                          token.current = activationToken();
                          setConfirmation('');
                          setConfirm('activate');
                        }}
                      >
                        {live ? 'Activate term' : 'Activate demo term'}
                      </button>
                    </>
                  )}
                </section>
              </>
            )}
            {live && !draft && <CurrentCabinetHandover />}
            {value.history.length > 0 && (
              <section className="panel">
                <h2>Previous terms</h2>
                {[...value.history].reverse().map((term) => (
                  <details key={term.id}>
                    <summary>
                      {term.label} · {formatDate(term.start_date, true)} –{' '}
                      {formatDate(term.end_date, true)}
                    </summary>
                    <Roster members={term.members} />
                  </details>
                ))}
              </section>
            )}
          </>
        )}
      </Resource>
      {!confirm && <ErrorNotice message={action.error} />}
      <button
        className="text-button"
        disabled={action.pending || state.loading}
        onClick={state.reload}
      >
        Refresh turnover
      </button>
      <Modal
        open={confirm !== null}
        title={confirm === 'activate' ? 'Activate this cabinet?' : 'Cancel this turnover?'}
        onClose={() => {
          if (!action.pending) setConfirm(null);
        }}
      >
        {confirm === 'activate' ? (
          <>
            <ActivationHandoverWarning />
            {live ? (
              <p>
                ClubOps will switch to the incoming cabinet for <strong>{draft?.label}</strong> at
                once. Officers who leave or change role are signed out; the former cabinet remains
                in history. Work and knowledge carry forward unchanged.
              </p>
            ) : (
              <p>
                The demo will switch to the incoming cabinet for <strong>{draft?.label}</strong>.
                The former cabinet remains in history.
              </p>
            )}
            <label className="field">
              <span>Type the term name to confirm</span>
              <input
                autoComplete="off"
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
              />
            </label>
          </>
        ) : (
          <p>The pending draft will be removed. Your active cabinet stays unchanged.</p>
        )}
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button
            className="button primary"
            disabled={
              action.pending ||
              !draft ||
              (confirm === 'activate' && confirmation.trim() !== draft.label)
            }
            onClick={() => {
              if (draft && value && confirm === 'activate')
                void change({
                  kind: 'activate',
                  id: draft.id,
                  revision: value.revision,
                  request_id: token.current,
                });
              else if (draft && value && confirm)
                void change({ kind: confirm, id: draft.id, revision: value.revision });
            }}
          >
            {confirm === 'activate' ? 'Confirm activation' : 'Confirm cancellation'}
          </button>
          <button className="button" disabled={action.pending} onClick={() => setConfirm(null)}>
            Keep working
          </button>
        </div>
      </Modal>
    </div>
  );
}

/** Opens an officer's handover questions, or prepares them (no model call, no notification). */
function StartInterview({ member }: { member: Member }) {
  const { api, me } = useApp();
  const navigate = useNavigate();
  const action = useAction();
  const [due, setDue] = useState(() => new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10));
  const found = useResource(
    () => api.handoverInterview(member.role, me.club.id, member.member_id),
    [api, member.role, member.member_id],
  );
  const page = `/handover/interview/${member.role}?member=${encodeURIComponent(member.member_id)}`;
  if (found.loading || found.error) return null;
  if (found.value) {
    const open = found.value;
    return (
      <>
        <Link className="button" to={page}>
          {open.status === 'done' ? 'See answers sent' : 'Open handover'}
          <span className="sr-only"> for {member.name}</span>
        </Link>
        {open.status === 'questions' && api.mode === 'http' && (
          <button
            className="button"
            disabled={action.pending}
            onClick={async () => {
              const result = await action.run(() => api.cancelHandover(member.role, open.id));
              if (result.ok) found.reload();
            }}
          >
            Cancel handover<span className="sr-only"> for {member.name}</span>
          </button>
        )}
        <ErrorNotice message={action.error} />
      </>
    );
  }
  return (
    <>
      <label>
        Answer by{' '}
        <input
          type="date"
          value={due}
          min={new Date().toISOString().slice(0, 10)}
          onChange={(e) => setDue(e.target.value)}
        />
      </label>
      <button
        className="button primary"
        disabled={action.pending || !due}
        onClick={async () => {
          const result = await action.run(() =>
            api.startHandover(member.role, member.member_id, me.club.id, false, due),
          );
          if (result.ok) navigate(page);
        }}
      >
        {action.pending ? 'Preparing…' : 'Start handover'}
        <span className="sr-only"> for {member.name}</span>
      </button>
    </>
  );
}

/** Live mode before a draft exists: the current cabinet's handovers (C-55) and the work they carry. */
function CurrentCabinetHandover() {
  const { api } = useApp();
  const members = useResource(() => api.cabinet(), [api]);
  const events = useResource(() => api.events(), [api]);
  return (
    <div className="turnover-flow">
      <section className="panel">
        <h2>Current cabinet</h2>
        <p>Start with the knowledge and unfinished work each role will carry forward.</p>
        <Resource loading={members.loading} error={members.error} retry={members.reload}>
          <ul className="handover-officers">
            {members.value
              ?.filter((m) => m.role !== 'adviser')
              .map((m) => (
                <li key={m.member_id}>
                  <div>
                    <strong>
                      {m.name}
                      <span>{m.role_name ?? roleLabels[m.role]}</span>
                    </strong>
                  </div>
                  <div className="compact-actions">
                    <Link className="button" to={`/handover?role=${m.role}`}>
                      Read role reference<span className="sr-only"> for {m.name}</span>
                    </Link>
                    <StartInterview member={m} />
                  </div>
                </li>
              ))}
          </ul>
          {members.value?.length === 0 && (
            <p>
              No officers have been added yet.{' '}
              <Link to="/settings#cabinet">Manage the cabinet</Link>.
            </p>
          )}
        </Resource>
      </section>
      <WorkToCarry events={events} />
    </div>
  );
}

export default function Turnover() {
  const { isPresident } = useApp();
  return (
    <>
      <PageHeading title="Cabinet turnover" />
      {!isPresident ? (
        <p>
          Only the president manages cabinet turnover.{' '}
          <Link to="/events">Return to your workspace</Link>.
        </p>
      ) : (
        <TurnoverFlow />
      )}
    </>
  );
}
