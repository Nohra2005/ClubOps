import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';
import { ArrowLeft, ArrowRight, Check } from 'lucide-react';
import { unfilledFields } from '../api/types';
import { useApp } from '../AppContext';
import type { AgentRun, EventFields } from '../api/types';
import { serverMayStillBeWorking, stillWaiting, type Follow } from './followRun';
import { storage } from '../api';
import { ApiError, isUnconfirmedMutation } from '../api/errors';
import { AgentSteps } from '../components/AgentSteps';
import { EventFieldsForm, validateEventFields } from '../components/EventFieldsForm';
import { PageHeading, ErrorNotice, Modal } from '../components/ui';
import { AiActivity } from '../components/AiActivity';
import { useAction } from '../hooks';
import { LimitedTextarea } from '../components/LimitedTextarea';
import { DEMO_TODAY } from '../api/fixtures';
import { pastStartInText, pastStartQuestion } from './plannerDate';

export const activePlanKey = (clubId: string, memberId: string) =>
  `clubops.active-plan.${clubId}.${memberId}`;
export function readActivePlan(key: string): { run: string; approve: string } {
  try {
    const value: unknown = JSON.parse(storage.getItem(key) || 'null');
    if (value && typeof value === 'object') {
      const { run, approve } = value as Record<string, unknown>;
      if (typeof run === 'string' && run)
        return { run, approve: typeof approve === 'string' ? approve : '' };
    }
  } catch {
    /* A damaged note is the same as none. */
  }
  return { run: '', approve: '' };
}

const FOLLOW_MS = 180_000; // how long the page follows a plan after its own wait ran out

export default function NewEvent() {
  const { api, me, hasFeature, notify, refresh } = useApp();
  const canEdit = hasFeature('plan_events');
  const navigate = useNavigate();
  const [search, setSearch] = useSearchParams();
  const descriptionKey = `clubops.unsent-event.${me.club.id}.${me.user.member_id}`;
  const startRecoveryKey = `${descriptionKey}.unconfirmed-start`;
  const [description, setDescription] = useState(() => storage.getItem(descriptionKey) ?? '');
  const [startUnconfirmed, setStartUnconfirmed] = useState(
    () => api.mode === 'http' && storage.getItem(startRecoveryKey) === 'yes',
  );
  const [separateRun, setSeparateRun] = useState(false);
  // The plan being made is kept per person, so leaving this page (to check Knowledge, say) does not drop it:
  // the run goes on in the server and the page picks it up again (F-716).
  const activeKey = activePlanKey(me.club.id, me.user.member_id);
  const saved = readActivePlan(activeKey);
  const [runId, setRunId] = useState(search.get('run') ?? saved.run);
  const approveFor = search.get('approve') ?? (search.get('run') ? '' : saved.approve);
  const [unconfirmedAction, setUnconfirmedAction] = useState<'answer' | 'continue'>();
  // Set by "Save and approve" in the details box: the rebuilt plan is approved once it is ready (F-645).
  const [run, setRun] = useState<AgentRun>();
  const [fields, setFields] = useState<EventFields>();
  const [pollRevision, setPollRevision] = useState(0);
  const [pollError, setPollError] = useState('');
  // After an answer whose wait ran out, the page keeps following the plan until it moves on (or a few minutes pass)
  // instead of showing an error: the server was most likely still working on it.
  const [following, setFollowing] = useState(false);
  const follow = useRef<Follow | undefined>(undefined);
  const [formError, setFormError] = useState('');
  const [startDateError, setStartDateError] = useState('');
  const [checked, setChecked] = useState(false);
  const action = useAction();
  useEffect(() => {
    if (runId && !search.get('run'))
      setSearch({ run: runId, ...(approveFor && { approve: approveFor }) }, { replace: true });
    if (runId) storage.setItem(activeKey, JSON.stringify({ run: runId, approve: approveFor }));
  }, [runId, approveFor]);
  useEffect(() => {
    if (!runId) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const controller = new AbortController();
    const poll = async () => {
      try {
        const next = await api.run(runId, controller.signal);
        if (!active) return;
        setRun(next);
        setUnconfirmedAction(undefined);
        setPollError('');
        if (follow.current) {
          const waiting = stillWaiting(next, follow.current);
          if (waiting && Date.now() - follow.current.since < FOLLOW_MS)
            timer = setTimeout(poll, 2000);
          else {
            const gaveUp = waiting;
            const gaveUpOn = follow.current.action;
            follow.current = undefined;
            setFollowing(false);
            if (gaveUp) setUnconfirmedAction(gaveUpOn);
          }
        }
        if (next.question?.kind === 'details' && next.details)
          setFields((current) => current ?? next.details);
        if (next.status === 'done' && next.event_id) {
          if (next.event_id === approveFor) {
            // Approve only the plan this run built, with every detail filled; anything else is left for a person.
            const event = await api.event(next.event_id);
            if (
              active &&
              event.status === 'planned' &&
              !event.plan_outdated &&
              !unfilledFields(event.fields).length
            ) {
              try {
                await api.approvePlan(event.event_id, event.revision);
                notify('Plan rebuilt with your details and approved.');
              } catch (error) {
                notify(
                  `Plan rebuilt but not approved: ${error instanceof Error ? error.message : 'unknown error'} Approve it on the event page.`,
                );
              }
            } else if (active) notify('Plan rebuilt. Check it, then approve it on the event page.');
          }
          storage.setItem(activeKey, '');
          if (!active) return;
          refresh();
          navigate(`/events/${encodeURIComponent(next.event_id)}`, { replace: true });
        } else if (next.status === 'working') timer = setTimeout(poll, 2000);
      } catch (error) {
        if (active && error instanceof ApiError && error.status === 404) {
          // A run that is gone (an old one kept here) is dropped, not retried for ever.
          storage.setItem(activeKey, '');
          setRunId('');
          setSearch({}, { replace: true });
        } else if (active)
          setPollError(error instanceof Error ? error.message : 'The plan could not be loaded.');
      }
    };
    poll();
    return () => {
      active = false;
      controller.abort();
      clearTimeout(timer);
    };
  }, [api, runId, pollRevision]);
  if (!canEdit) return <Navigate to="/events" replace />;
  const plannerNow = () =>
    api.mode === 'demo' ? new Date(`${DEMO_TODAY}T00:00:00+03:00`) : new Date();
  async function start(confirmedSeparateRun = false) {
    if (startUnconfirmed && !confirmedSeparateRun) return;
    setSeparateRun(false);
    const pastStart = pastStartInText(description, plannerNow());
    setStartDateError(pastStart ?? '');
    if (pastStart) return;
    storage.setItem(startRecoveryKey, 'yes');
    const result = await action.run(async () => {
      try {
        return await api.plan(description);
      } catch (error) {
        // Demo fault injection rejects before making any write; only HTTP can lose an acknowledgement.
        const unconfirmed = api.mode === 'http' && isUnconfirmedMutation(error);
        setStartUnconfirmed(unconfirmed);
        if (!unconfirmed) storage.setItem(startRecoveryKey, '');
        throw error;
      }
    });
    if (result.ok) {
      storage.setItem(startRecoveryKey, '');
      setStartUnconfirmed(false);
      // Saved before anything else, so a person who left meanwhile still finds the plan again.
      storage.setItem(activeKey, JSON.stringify({ run: result.value.run_id, approve: '' }));
      setRunId(result.value.run_id);
      setSearch({ run: result.value.run_id });
    }
  }
  async function answer(text: string) {
    if (unconfirmedAction) return;
    const result = await action.run(async () => {
      try {
        return await api.answerRun(runId, text);
      } catch (error) {
        // The server keeps planning after the wait ends (a slow reply, a proxy cut): follow it quietly (F-724).
        if (serverMayStillBeWorking(error)) return null;
        if (isUnconfirmedMutation(error)) setUnconfirmedAction('answer');
        throw error;
      }
    });
    if (result.ok && result.value === null) {
      follow.current = {
        from: run?.steps_used ?? 0,
        since: Date.now(),
        status: run?.status ?? 'waiting_for_user',
        action: 'answer',
      };
      setFollowing(true);
      setPollRevision((n) => n + 1);
    } else if (result.ok && result.value) {
      setRun(result.value);
      setPollRevision((n) => n + 1);
    }
  }
  return (
    <div className="planning-page">
      <Link to="/events" className="back-link">
        <ArrowLeft size={14} /> All events
      </Link>
      <PageHeading
        title={
          run?.question?.kind === 'details'
            ? "Let's check the details."
            : runId
              ? 'A plan is taking shape.'
              : 'What are you planning?'
        }
      />
      <ol className="flow-steps" aria-label="Planning progress">
        <li className={!runId ? 'current' : 'complete'}>
          <span>{runId ? <Check size={12} /> : '1'}</span>Describe it
        </li>
        <li className={run?.question?.kind === 'details' ? 'current' : runId ? 'complete' : ''}>
          <span>{runId && run?.question?.kind !== 'details' ? <Check size={12} /> : '2'}</span>Check
          the details
        </li>
        <li className={runId && run?.question?.kind !== 'details' ? 'current' : ''}>
          <span>3</span>Build the plan
        </li>
      </ol>
      {approveFor && runId && (
        <p className="notice">
          This plan is approved as soon as it is ready. If ClubOps asks something or stops, nothing
          is approved: answer it, or approve on the event page.
        </p>
      )}
      {!runId ? (
        <section className="panel describe-panel">
          <p>
            A date, a place, a rough head count. Share what you know; ClubOps will ask about the
            rest.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              start();
            }}
          >
            <label className="field">
              <span className="sr-only">Describe your event</span>
              <LimitedTextarea
                rows={7}
                required
                minLength={5}
                maxLength={2000}
                placeholder="A sunset 5K next Thursday, about 30 people, with coffee afterward…"
                value={description}
                onChange={(e) => {
                  setStartDateError('');
                  setDescription(e.target.value);
                  storage.setItem(descriptionKey, e.target.value);
                }}
              />
            </label>
            <div className="describe-bottom">
              <span>
                One click starts one run.
                <br />
                <strong>Up to $0.05 per run</strong>
              </span>
              <button
                className="button primary"
                disabled={action.pending || startUnconfirmed || description.trim().length < 5}
              >
                {action.pending ? 'Starting…' : 'Plan it'}
                <ArrowRight size={15} />
              </button>
            </div>
            <ErrorNotice
              message={startDateError || action.error}
              retry={startDateError || startUnconfirmed ? undefined : () => start()}
            />
            {startUnconfirmed && (
              <div className="notice warning" role="status">
                <div>
                  <strong>The previous start was not confirmed.</strong>
                  <p>
                    It may already have created a plan. Check your saved events before starting a
                    separate run.
                  </p>
                  <div className="form-actions">
                    <Link to="/events" className="button" onClick={refresh}>
                      Check saved events
                    </Link>
                    <button
                      type="button"
                      className="text-button"
                      onClick={() => setSeparateRun(true)}
                    >
                      Start a separate run
                    </button>
                  </div>
                </div>
              </div>
            )}
            {action.pending && <AiActivity label="Starting your plan…" />}
          </form>
        </section>
      ) : (
        <>
          {!run && !pollError && (
            <section className="agent-panel agent-initial">
              <AiActivity label="Starting your plan…" />
            </section>
          )}
          {run?.question?.kind === 'details' && fields && (
            <form
              className="panel"
              onSubmit={(e) => {
                e.preventDefault();
                const error =
                  pastStartQuestion(fields.date, fields.time, plannerNow()) ??
                  validateEventFields(fields);
                setFormError(error ?? '');
                if (!error) answer(JSON.stringify(fields));
              }}
            >
              <div className="panel-header">
                <div>
                  <h2>A few details before we begin.</h2>
                  <p>Yellow values were guessed. Check them before confirming.</p>
                </div>
              </div>
              <EventFieldsForm
                fields={fields}
                origins={run.origins}
                onChange={(next) => {
                  setFormError('');
                  setFields(next);
                }}
              />
              <label className="check-line">
                <input
                  type="checkbox"
                  required
                  checked={checked}
                  onChange={(e) => setChecked(e.target.checked)}
                />
                I checked the details, including any guessed values.
              </label>
              <ErrorNotice message={formError || action.error} />
              <div className="form-actions">
                <button className="button primary" disabled={action.pending || !checked}>
                  {action.pending ? 'Confirming…' : 'Confirm details'}
                  <ArrowRight size={15} />
                </button>
                <span className="inline-note">The agent can still ask about anything missing.</span>
              </div>
            </form>
          )}
          {run && (
            <AgentSteps
              run={run}
              pending={action.pending || following}
              unconfirmedAction={unconfirmedAction}
              connectionPaused={Boolean(pollError)}
              onCheckStatus={() => {
                action.clearError();
                setPollRevision((n) => n + 1);
              }}
              error={action.error}
              onAnswer={answer}
              validateAnswer={(text, question) => pastStartInText(text, plannerNow(), question)}
              resumeSameRun={api.mode === 'http'}
              onContinue={async () => {
                if (unconfirmedAction) return;
                const result = await action.run(async () => {
                  try {
                    return await api.continueRun(runId);
                  } catch (error) {
                    if (serverMayStillBeWorking(error)) return null;
                    if (isUnconfirmedMutation(error)) setUnconfirmedAction('continue');
                    throw error;
                  }
                });
                if (result.ok && result.value === null) {
                  follow.current = {
                    from: run?.steps_used ?? 0,
                    since: Date.now(),
                    status: run?.status ?? 'limit_reached',
                    action: 'continue',
                  };
                  setFollowing(true);
                  setPollRevision((n) => n + 1);
                } else if (result.ok && result.value) {
                  setRunId(result.value.run_id);
                  setSearch({
                    run: result.value.run_id,
                    ...(approveFor && { approve: approveFor }),
                  });
                  setRun(undefined);
                  setPollRevision((n) => n + 1);
                }
              }}
              onStop={async () => {
                storage.setItem(activeKey, '');
                if (api.mode === 'http') {
                  navigate(
                    run.event_id ? `/events/${encodeURIComponent(run.event_id)}` : '/events',
                  );
                  return;
                }
                const result = await action.run(() => api.stopRun(runId));
                if (result.ok && run.event_id)
                  navigate(`/events/${encodeURIComponent(run.event_id)}`);
              }}
            />
          )}
          <ErrorNotice message={pollError} retry={() => setPollRevision((n) => n + 1)} />
        </>
      )}
      <Modal open={separateRun} title="Start a separate run?" onClose={() => setSeparateRun(false)}>
        <p>
          The earlier request may still be running or saved. A separate run can duplicate it and has
          its own allowance of up to $0.05.
        </p>
        <div className="form-actions">
          <button
            className="button primary"
            disabled={action.pending || description.trim().length < 5}
            onClick={() => start(true)}
          >
            Start a new run
          </button>
          <button className="button" onClick={() => setSeparateRun(false)}>
            Cancel
          </button>
        </div>
      </Modal>
    </div>
  );
}
