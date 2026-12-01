import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router';
import {
  ArrowLeft,
  Bell,
  ChevronDown,
  CalendarDays,
  Clock3,
  Copy,
  Download,
  Edit3,
  LockKeyhole,
  MapPin,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useApp } from '../AppContext';
import { DEMO_TODAY } from '../api/fixtures';
import {
  draftLabels,
  roleLabels,
  roles,
  type EventDetail as EventData,
  type ProposalAnswer,
  type DraftType,
  type Warning,
} from '../api/types';
import { AgentSteps } from '../components/AgentSteps';
import { reminderFingerprint } from './reminderState';
import { DraftCard } from '../components/DraftCard';
import { EventFieldsForm, validateEventFields } from '../components/EventFieldsForm';
import { Feedback } from '../components/Feedback';
import {
  PageHeading,
  ApproveBar,
  EmptyState,
  ErrorNotice,
  FilterTabs,
  Modal,
  OriginTag,
  Resource,
  SourceChip,
  StatusBadge,
} from '../components/ui';
import { useAction, useResource } from '../hooks';
import { copyText, downloadText, formatDate, formatTime, todayInBeirut } from '../lib';

function EditEvent({
  event,
  onClose,
  onSaved,
}: {
  event: EventData;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { api } = useApp();
  const action = useAction();
  const [fields, setFields] = useState(event.fields);
  const [error, setError] = useState('');
  return (
    <Modal open title="Edit event details" onClose={onClose}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const error = validateEventFields(fields);
          setError(error ?? '');
          if (error) return;
          const result = await action.run(() => api.editEvent(event.event_id, fields));
          if (result.ok) onSaved();
        }}
      >
        <p>
          Changing details creates a new revision. Review a rebuilt plan before approving it again.
        </p>
        <EventFieldsForm fields={fields} onChange={setFields} />
        <ErrorNotice message={error || action.error} />
        <div className="form-actions">
          <button className="button primary" disabled={action.pending}>
            {action.pending ? 'Saving…' : 'Save details'}
          </button>
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
        </div>
      </form>
    </Modal>
  );
}

function ProposalRow({ answer, onSaved }: { answer: ProposalAnswer; onSaved: () => void }) {
  const { api, hasFeature } = useApp();
  const canEdit = hasFeature('plan_events');
  const { id = '' } = useParams();
  const action = useAction();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(answer.value);
  return (
    <div className={`proposal-row${!answer.value ? ' is-missing' : ''}`}>
      <span className="question-number">{answer.field_id.toUpperCase()}</span>
      <div>
        <div className="proposal-label">
          <h3>{answer.label}</h3>
          <OriginTag origin={answer.origin} />
        </div>
        {editing ? (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const result = await action.run(() => api.saveProposal(id, answer.field_id, value));
              if (result.ok) {
                setEditing(false);
                onSaved();
              }
            }}
          >
            <label className="field">
              <span className="sr-only">Answer to {answer.label}</span>
              <textarea
                value={value}
                onChange={(e) => setValue(e.target.value)}
                rows={3}
                maxLength={3000}
                autoFocus
              />
            </label>
            <div className="form-actions">
              <button className="button small primary" disabled={action.pending}>
                Save answer
              </button>
              <button className="button small" type="button" onClick={() => setEditing(false)}>
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <>
            <p className={!answer.value ? 'missing-value' : ''}>
              {api.mode === 'http' && answer.field_id === 'q05'
                ? 'Enter your AUB ID directly in the OSA form. ClubOps does not save it.'
                : answer.value || 'Needs your input'}
            </p>
            {answer.source ? (
              <SourceChip source={answer.source} />
            ) : (
              answer.value && <span className="source-note">Confirmed event details</span>
            )}
          </>
        )}
        <ErrorNotice message={action.error} />
      </div>
      {canEdit && api.mode === 'demo' && !editing && (
        <button
          className="icon-button"
          aria-label={`Edit ${answer.label}`}
          onClick={() => setEditing(true)}
        >
          <Edit3 size={14} />
        </button>
      )}
    </div>
  );
}

function RunPlanner({ event, onSaved }: { event: EventData; onSaved: () => void }) {
  const { api, hasFeature } = useApp();
  const canEdit = hasFeature('plan_events');
  const action = useAction();
  const [leaders, setLeaders] = useState(event.leaders);
  const [route, setRoute] = useState(event.route);
  const [editing, setEditing] = useState(false);
  return (
    <section className="panel run-planner">
      <div className="panel-header">
        <div>
          <h3>The run planner</h3>
          <p>Route, pace groups, and who is leading the way.</p>
        </div>
        {canEdit && (
          <button className="text-button" onClick={() => setEditing(!editing)}>
            {editing ? 'Cancel' : 'Edit groups'}
          </button>
        )}
      </div>
      {leaders.filter((l) => l.name.trim()).length < 3 && (
        <div className="notice warning">
          Fewer than 3 leaders are assigned. Check coverage before the run.
        </div>
      )}
      {editing ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const result = await action.run(() => api.saveLeaders(event.event_id, leaders, route));
            if (result.ok) {
              setEditing(false);
              onSaved();
            }
          }}
        >
          <label className="field">
            <span>Route</span>
            <input
              value={route}
              onChange={(e) => setRoute(e.target.value)}
              required
              maxLength={500}
            />
          </label>
          {leaders.map((leader, i) => (
            <div className="leader-edit" key={leader.id}>
              <label className="field">
                <span>Leader {i + 1}</span>
                <input
                  value={leader.name}
                  required
                  maxLength={120}
                  onChange={(e) =>
                    setLeaders(
                      leaders.map((l) => (l.id === leader.id ? { ...l, name: e.target.value } : l)),
                    )
                  }
                />
              </label>
              <label className="field">
                <span>Pace group</span>
                <input
                  value={leader.pace}
                  required
                  maxLength={120}
                  onChange={(e) =>
                    setLeaders(
                      leaders.map((l) => (l.id === leader.id ? { ...l, pace: e.target.value } : l)),
                    )
                  }
                />
              </label>
              <button
                className="icon-button"
                type="button"
                aria-label={`Remove leader ${i + 1}`}
                onClick={() => setLeaders(leaders.filter((l) => l.id !== leader.id))}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
          <div className="form-actions">
            <button
              type="button"
              className="button small"
              onClick={() =>
                setLeaders([...leaders, { id: crypto.randomUUID(), name: '', pace: '' }])
              }
            >
              <Plus size={12} /> Add leader
            </button>
            <button className="button small primary" disabled={action.pending}>
              Save groups
            </button>
          </div>
          <ErrorNotice message={action.error} />
        </form>
      ) : (
        <>
          <p className="inline-note">
            <MapPin size={12} /> {event.route}
          </p>
          <div className="leader-list">
            {event.leaders.map((l) => (
              <div key={l.id}>
                <span className="avatar">
                  {l.name
                    .split(' ')
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join('')}
                </span>
                <strong>
                  {l.name}
                  <small>{l.pace}</small>
                </strong>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function AfterEvent({ event, onSaved }: { event: EventData; onSaved: () => void }) {
  const { api, hasFeature, notify, refresh } = useApp();
  const canEdit = hasFeature('upload');
  const action = useAction();
  const [answers, setAnswers] = useState<Record<string, string>>(
    event.after_event ?? {
      attendance: '',
      went_well: '',
      went_wrong: '',
      sponsors: '',
      remember: '',
    },
  );
  if (event.fields.date > (api.mode === 'demo' ? DEMO_TODAY : todayInBeirut()))
    return (
      <EmptyState
        title="The story isn't finished yet."
        description={`The after-event form opens on ${formatDate(event.fields.date)}. Come back to keep the lessons once the event is over.`}
        action={
          <span className="locked-note">
            <LockKeyhole size={14} /> Available after the event
          </span>
        }
      />
    );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const result = await action.run(() => api.afterEvent(event.event_id, answers));
    if (result.ok) {
      notify('Lessons sent to Review. They are not approved facts yet.');
      refresh();
      onSaved();
    }
  }
  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Keep the good lessons.</h2>
          <p>Your answers become proposals in Review. Nothing is learned silently.</p>
        </div>
      </div>
      <form onSubmit={submit}>
        <div className="form-grid">
          {[
            { key: 'attendance', label: 'How many people came?' },
            { key: 'sponsors', label: 'Which sponsors helped?' },
            { key: 'went_well', label: 'What went well?' },
            { key: 'went_wrong', label: 'What could be better?' },
            { key: 'remember', label: 'Anything the next cabinet should remember?' },
          ].map(({ key, label }) => (
            <label className={`field${key === 'remember' ? ' wide' : ''}`} key={key}>
              <span>{label}</span>
              {key === 'attendance' ? (
                <input
                  type="number"
                  min="0"
                  step="1"
                  required
                  value={answers[key]}
                  onChange={(e) => setAnswers({ ...answers, [key]: e.target.value })}
                  readOnly={!canEdit}
                />
              ) : (
                <textarea
                  rows={3}
                  value={answers[key]}
                  maxLength={2000}
                  onChange={(e) => setAnswers({ ...answers, [key]: e.target.value })}
                  readOnly={!canEdit}
                />
              )}
            </label>
          ))}
        </div>
        {canEdit && (
          <div className="form-actions">
            <button className="button primary" disabled={action.pending}>
              {action.pending
                ? 'Saving…'
                : event.after_event
                  ? 'Update after-event form'
                  : 'Send lessons to Review'}
            </button>
          </div>
        )}
        <ErrorNotice message={action.error} />
      </form>
      {event.drafts.impact_report && (
        <div className="impact-draft">
          <DraftCard
            type="impact_report"
            draft={event.drafts.impact_report}
            canEdit={hasFeature('drafts')}
            onGenerate={async (instruction) => {
              await api.draft(event.event_id, 'impact_report', instruction);
              onSaved();
            }}
            onSave={async (text) => {
              await api.saveDraft(event.event_id, 'impact_report', text);
              onSaved();
            }}
          />
        </div>
      )}
    </div>
  );
}

function EventReminders({ warnings, storageKey }: { warnings: Warning[]; storageKey: string }) {
  const signatures = warnings.map(reminderFingerprint);
  const [closed, setClosed] = useState<string[]>(() => {
    try {
      const value: unknown = JSON.parse(localStorage.getItem(storageKey) ?? '[]');
      return Array.isArray(value)
        ? value.filter((item): item is string => typeof item === 'string')
        : [];
    } catch {
      return [];
    }
  });
  const [opened, setOpened] = useState(false);
  const hasNew = signatures.some((signature) => !closed.includes(signature));
  const open = opened || hasNew;
  if (!warnings.length) return null;
  return (
    <section className="event-reminders" aria-label="Event reminders">
      <button
        type="button"
        className="event-reminders-toggle"
        aria-expanded={open}
        onClick={() => {
          if (open) {
            setOpened(false);
            setClosed(signatures);
            try {
              localStorage.setItem(storageKey, JSON.stringify(signatures));
            } catch {
              /* stays closed for this visit */
            }
          } else setOpened(true);
        }}
      >
        <Bell size={18} />{' '}
        <span>
          <strong>Reminders</strong>
          <small>
            {warnings.length} {warnings.length === 1 ? 'item' : 'items'} to keep in mind
          </small>
        </span>
        <ChevronDown size={18} />
      </button>
      <div className={`reminders-disclosure${open ? ' is-open' : ''}`} inert={!open}>
        <div className="event-reminders-list">
          {warnings.map((w) => (
            <article key={w.warning_id}>
              <strong>{w.name}</strong>
              {w.why && <p>{w.why}</p>}
              <SourceChip source={w.source} />
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

/** What still stops approval, asked once with an answer box each (D-276, F-530). Answers are kept with the
 * event, so a rebuild or an edit never asks them again (F-548); "Ask OSA" was removed (D-285). */
function BeforeYouApprove({ event, canEdit }: { event: EventData; canEdit: boolean }) {
  const { api, notify } = useApp();
  const action = useAction();
  const navigate = useNavigate();
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const rows = event.before_approval ?? [];
  const kept = event.answers ?? [];
  const keptAnswers = kept.length > 0 && (
    <details className="before-approval-answers">
      <summary>Your answers ({kept.length}), kept for every update of the plan</summary>
      <ul>
        {kept.map((a, i) => (
          <li key={i}>
            <strong>{a.question}</strong> {a.answer}
          </li>
        ))}
      </ul>
    </details>
  );
  if (rows.length === 0) return keptAnswers || null;
  const given = rows.filter((r) => (answers[r.key] ?? '').trim());
  return (
    <section className="notice warning before-approval" aria-label="Before you approve">
      <div>
        <strong>Before you approve: {rows.length} open.</strong>
        <p>
          The OSA proposal needs these. Answer what you know; the agent updates the plan with your
          answers (one AI run, cost limit $0.05). Each is asked once: if you don't know, say so (for
          example &quot;ask OSA&quot;) and it moves to the approvals list as a question for OSA.
        </p>
        {rows.map((row) => (
          <div className="before-approval-row" key={row.key}>
            <label htmlFor={`answer-${row.key}`}>
              <strong>{row.label}</strong>
              <span>
                {row.question}
                {row.ask ? ` If the cabinet doesn't know, ask ${row.ask}.` : ''}
              </span>
            </label>
            {canEdit && (
              <div className="compact-actions">
                <input
                  id={`answer-${row.key}`}
                  value={answers[row.key] ?? ''}
                  maxLength={1000}
                  disabled={action.pending}
                  onChange={(e) => setAnswers({ ...answers, [row.key]: e.target.value })}
                />
              </div>
            )}
          </div>
        ))}
        {keptAnswers}
        <ErrorNotice message={action.error} />
        {canEdit && (
          <button
            className="button primary small"
            disabled={action.pending || given.length === 0}
            onClick={async () => {
              const result = await action.run(() =>
                api.answerQuestions(
                  event.event_id,
                  given.map((r) => ({
                    key: r.key,
                    question: r.question,
                    answer: answers[r.key].trim(),
                  })),
                ),
              );
              if (result.ok) {
                notify('Answers saved. The agent is updating the plan.');
                navigate(`/events/new?run=${encodeURIComponent(result.value.run_id)}`);
              }
            }}
          >
            {action.pending
              ? 'Sending…'
              : `Send ${given.length || ''} answer${given.length === 1 ? '' : 's'} and update the plan`}
          </button>
        )}
      </div>
    </section>
  );
}

export default function EventDetail() {
  const { id = '' } = useParams();
  const { api, me, hasFeature, notify, refresh } = useApp();
  const canEdit = hasFeature('plan_events');
  const event = useResource(() => api.event(id), [api, id], true);
  const members = useResource(() => api.cabinet(), [api]);
  const action = useAction();
  const navigate = useNavigate();
  const [search, setSearch] = useSearchParams();
  const tab = search.get('tab') ?? 'approvals';
  const [editing, setEditing] = useState(false);
  const [rebuild, setRebuild] = useState(false);
  const [calling, setCalling] = useState<'cancel' | 'delete' | null>(null);
  const data = event.value?.event_id === id ? event.value : undefined;
  const reloaded = () => {
    event.reload();
    refresh();
  };
  return (
    <>
      <Link to="/events" className="back-link">
        <ArrowLeft size={14} /> All events
      </Link>
      <Resource
        loading={!data && event.loading}
        error={!data ? event.error : undefined}
        retry={event.reload}
      >
        {data && (
          <>
            <PageHeading
              title={data.title}
              description={`Revision ${data.revision} ? ${formatDate(data.start, true)} · ${formatTime(data.start)}–${formatTime(data.end)} · ${data.venue}`}
              action={
                <div className="event-heading-actions">
                  <StatusBadge status={data.status} />
                  {canEdit && (
                    <button className="button" onClick={() => setEditing(true)}>
                      <Edit3 size={13} /> Edit details
                    </button>
                  )}
                </div>
              }
            />
            <div className="event-facts">
              <span>
                <CalendarDays size={14} />
                {formatDate(data.start)}
              </span>
              <span>
                <Clock3 size={14} />
                {formatTime(data.start)}
              </span>
              <span>
                <MapPin size={14} />
                {data.venue}
              </span>
              <span className="event-facts-right">
                {data.tasks_done} of {data.task_count} tasks done
              </span>
            </div>
            {data.plan_outdated && (
              <div className="notice warning">
                <RefreshCw size={17} />
                <div>
                  <strong>Plan is out of date — rebuild.</strong>
                  <p>The event details changed. Review a fresh plan before approving.</p>
                  {canEdit && (
                    <button
                      className="button small"
                      onClick={() => setRebuild(true)}
                      disabled={action.pending}
                    >
                      Rebuild plan
                    </button>
                  )}
                </div>
              </div>
            )}
            {data.agent_run?.infeasible && (
              <div className="notice error">
                <div>
                  <strong>
                    Too late for: {data.agent_run.infeasible.name} (needs{' '}
                    {data.agent_run.infeasible.lead_time_days} days).
                  </strong>
                  <p>
                    Earliest possible date: {formatDate(data.agent_run.infeasible.earliest_date)}.
                  </p>
                  {canEdit && (
                    <button className="button small" onClick={() => setEditing(true)}>
                      Change date
                    </button>
                  )}
                </div>
              </div>
            )}
            <EventReminders
              key={`${api.mode}:${me.club.id}:${me.user.member_id}:${id}`}
              storageKey={JSON.stringify([
                'clubops-reminders-v1',
                api.mode,
                me.club.id,
                me.user.member_id,
                id,
              ])}
              warnings={data.warnings ?? []}
            />
            <BeforeYouApprove event={data} canEdit={canEdit} />
            <FilterTabs
              value={tab}
              onChange={(tab) => setSearch({ tab })}
              label="Event sections"
              options={[
                { value: 'approvals', label: 'Approvals', count: data.approvals.length },
                { value: 'tasks', label: 'Tasks', count: data.tasks.length },
                { value: 'proposal', label: 'Proposal' },
                { value: 'drafts', label: 'Drafts' },
                { value: 'tips', label: 'Tips' },
                { value: 'after', label: 'After the event' },
              ]}
            />
            {tab === 'approvals' && (
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2>What needs a green light?</h2>
                    <p>Check why each item applies and the source behind it.</p>
                  </div>
                </div>
                {event.error && (
                  <ErrorNotice
                    message="Could not refresh the event. Your displayed information may be out of date."
                    retry={event.reload}
                  />
                )}
                <ErrorNotice message={action.error} />
                <div className="approval-list">
                  {data.approvals
                    .filter((row) => row.status !== 'not_needed')
                    // an open question is asked in "Before you approve", not ticked here (F-530)
                    .filter(
                      (row) => !(data.before_approval && row.uncertain && row.status === 'needed'),
                    )
                    .map((row) => (
                      <div
                        className={`approval-row${row.uncertain ? ' uncertain-row' : ''}`}
                        key={row.approval_id}
                      >
                        {canEdit ? (
                          <input
                            type="checkbox"
                            className="approval-check"
                            aria-label={`Done: ${row.name}`}
                            checked={row.status === 'done'}
                            disabled={action.pending}
                            onChange={async (e) => {
                              const result = await action.run(() =>
                                api.approval(
                                  id,
                                  row.approval_id,
                                  e.target.checked ? 'done' : 'needed',
                                ),
                              );
                              if (result.ok) event.reload();
                            }}
                          />
                        ) : (
                          <StatusBadge status={row.status} />
                        )}
                        <div>
                          <h3>{row.name}</h3>
                          {row.uncertain && row.question ? (
                            <p className="approval-question">
                              {row.question}
                              {row.ask ? ` If the cabinet doesn't know, ask ${row.ask}.` : ''}
                            </p>
                          ) : (
                            <p>{row.why}</p>
                          )}
                          <SourceChip source={row.source} />
                        </div>
                        <div className="approval-deadline">
                          {row.deadline && (
                            <>
                              <span>Due</span>
                              <strong>{formatDate(row.deadline)}</strong>
                            </>
                          )}
                          {row.uncertain && (
                            <StatusBadge
                              status={row.status === 'ask_osa' ? 'ask_osa' : 'uncertain'}
                            />
                          )}
                        </div>
                        {canEdit && (
                          <button
                            type="button"
                            className="approval-remove"
                            aria-label={`Remove, not needed for this event: ${row.name}`}
                            title="Not needed for this event"
                            disabled={action.pending}
                            onClick={async () => {
                              const result = await action.run(() =>
                                api.approval(id, row.approval_id, 'not_needed'),
                              );
                              if (result.ok) {
                                notify('Approval moved to Removed approvals.');
                                event.reload();
                              }
                            }}
                          >
                            ✕
                          </button>
                        )}
                      </div>
                    ))}
                </div>
                {data.approvals.some((row) => row.status === 'not_needed') && (
                  <section className="removed-approvals" aria-label="Removed approvals">
                    <h3>Removed approvals</h3>
                    <p>These no longer appear in your plan. You can restore them if needed.</p>
                    <ul>
                      {data.approvals
                        .filter((row) => row.status === 'not_needed')
                        .map((row) => (
                          <li key={row.approval_id}>
                            <span>{row.name}</span>
                            <button
                              type="button"
                              className="button small"
                              disabled={action.pending}
                              onClick={async () => {
                                const result = await action.run(() =>
                                  api.approval(id, row.approval_id, 'needed'),
                                );
                                if (result.ok) {
                                  notify('Approval restored.');
                                  event.reload();
                                }
                              }}
                            >
                              Restore
                            </button>{' '}
                          </li>
                        ))}
                    </ul>
                  </section>
                )}
                {(data.not_needed ?? []).some((r) => r.lifted) && (
                  <div className="lifted-list">
                    <h3>Dropped because of your answers</h3>
                    {(data.not_needed ?? [])
                      .filter((r) => r.lifted)
                      .map((r) => (
                        <p key={r.item_id}>
                          <strong>{r.title}</strong>: {r.why}
                          {r.quote && <> (you said: “{r.quote}”)</>}{' '}
                          <SourceChip source={r.source} />
                        </p>
                      ))}
                    <p>Wrong? Change the answer and plan again; the rule comes back.</p>
                  </div>
                )}
                {(data.not_needed ?? []).some((r) => !r.lifted) && (
                  <details className="not-needed">
                    <summary>
                      Not needed for this event (
                      {(data.not_needed ?? []).filter((r) => !r.lifted).length})
                    </summary>
                    {(data.not_needed ?? [])
                      .filter((r) => !r.lifted)
                      .map((r) => (
                        <p key={r.item_id}>
                          <strong>{r.title}</strong>: not needed because {r.why}
                          {r.quote && <> (“{r.quote}”)</>}
                        </p>
                      ))}
                  </details>
                )}
              </section>
            )}
            {tab === 'tasks' && (
              <>
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h2>A clear next step.</h2>
                      <p>Tasks are assigned by role, so they stay with the club.</p>
                    </div>
                  </div>
                  <div className="task-list">
                    {[...data.tasks]
                      .sort((a, b) => a.due.localeCompare(b.due))
                      .map((task) => (
                        <div
                          className={`task-row${task.state === 'done' ? ' task-done' : ''}`}
                          key={task.task_id}
                        >
                          {hasFeature('tasks') ? (
                            <input
                              type="checkbox"
                              aria-label={`Mark ${task.title} done`}
                              checked={task.state === 'done'}
                              disabled={action.pending}
                              onChange={async (e) => {
                                const result = await action.run(() =>
                                  api.task(task.task_id, {
                                    state: e.target.checked
                                      ? 'done'
                                      : task.due <
                                          (api.mode === 'demo' ? DEMO_TODAY : todayInBeirut())
                                        ? 'overdue'
                                        : 'todo',
                                  }),
                                );
                                if (result.ok) reloaded();
                              }}
                            />
                          ) : (
                            <span className="task-read-marker">
                              {task.state === 'done' ? '✓' : '○'}
                            </span>
                          )}
                          <div className="task-title">
                            <h3>{task.title}</h3>
                            {task.source && <SourceChip source={task.source} />}
                            {task.from_item && <span className="inline-note">Club habit</span>}
                            {task.draft_type && (
                              <button
                                type="button"
                                className="link-button"
                                onClick={() =>
                                  setSearch({
                                    tab: task.draft_type === 'impact_report' ? 'after' : 'drafts',
                                  })
                                }
                              >
                                {data.drafts[task.draft_type] ? 'Open' : 'Write'} the{' '}
                                {draftLabels[task.draft_type].toLowerCase()} draft
                              </button>
                            )}
                          </div>
                          <div>
                            <span className="due-label">{formatDate(task.due)}</span>
                            <StatusBadge status={task.state} />
                          </div>
                          {hasFeature('tasks') ? (
                            <select
                              aria-label={`Role for ${task.title}`}
                              value={task.owner_role}
                              title={
                                members.value?.find((m) => m.role === task.owner_role)?.name ??
                                'No role holder assigned'
                              }
                              onChange={async (e) => {
                                const result = await action.run(() =>
                                  api.task(task.task_id, {
                                    owner_role: e.target.value as typeof task.owner_role,
                                  }),
                                );
                                if (result.ok) event.reload();
                              }}
                              disabled={action.pending}
                            >
                              {roles
                                .filter((r) => r !== 'adviser')
                                .map((role) => (
                                  <option key={role} value={role}>
                                    {roleLabels[role]}
                                  </option>
                                ))}
                            </select>
                          ) : (
                            <span className="role-label">{roleLabels[task.owner_role]}</span>
                          )}
                        </div>
                      ))}
                  </div>
                </section>
                {data.event_type === 'weekly_run' && (
                  <RunPlanner event={data} onSaved={event.reload} />
                )}
              </>
            )}
            {tab === 'proposal' && (
              <section className="panel proposal-panel">
                <div className="panel-header">
                  <div>
                    <h2>The OSA proposal draft</h2>
                    <p>33 questions. Check missing answers and every source before submitting.</p>
                  </div>
                  <div className="compact-actions">
                    <button
                      className="button small"
                      onClick={async () => {
                        const result = await action.run(() =>
                          copyText(
                            data.proposal
                              .map(
                                (a) =>
                                  `${a.field_id.toUpperCase()} · ${a.label}\n${a.value || '[Needs your input]'}`,
                              )
                              .join('\n\n'),
                          ),
                        );
                        if (result.ok) notify('Proposal copied. Nothing was submitted.');
                      }}
                    >
                      <Copy size={12} /> Copy all
                    </button>
                    <button
                      className="button small"
                      onClick={() =>
                        downloadText(
                          `${data.event_id}-proposal.txt`,
                          data.proposal
                            .map(
                              (a) =>
                                `${a.field_id.toUpperCase()} · ${a.label}\n${a.value || '[Needs your input]'}`,
                            )
                            .join('\n\n'),
                        )
                      }
                    >
                      <Download size={12} /> Download text
                    </button>
                  </div>
                </div>
                {api.mode === 'demo' && (
                  <p className="inline-note">
                    Use sample information in this demo. This draft is never submitted to OSA.
                  </p>
                )}
                {api.mode === 'http' && (
                  <p className="inline-note">
                    Copy these answers into the OSA form and make any corrections there. To update
                    event details in ClubOps, use Edit details and rebuild the plan.
                  </p>
                )}
                {data.proposal.map((answer) => (
                  <ProposalRow
                    key={`${answer.field_id}-${answer.value}`}
                    answer={answer}
                    onSaved={event.reload}
                  />
                ))}
              </section>
            )}
            {tab === 'drafts' && (
              <>
                <p className="inline-note">
                  Write only what you need. Each Write draft or Rewrite click uses AI. All text
                  stays a draft until you copy or open it.
                </p>
                <div className="draft-grid">
                  {(
                    [
                      'announcement',
                      'reminder',
                      'sponsor_email',
                      'instagram',
                      'poster',
                      'expense',
                    ] as DraftType[]
                  ).map((type) => (
                    <DraftCard
                      key={type}
                      type={type}
                      draft={data.drafts[type]}
                      canEdit={hasFeature('drafts')}
                      onGenerate={async (instruction) => {
                        await api.draft(id, type, instruction);
                        event.reload();
                      }}
                      onSave={async (text) => {
                        await api.saveDraft(id, type, text);
                        event.reload();
                      }}
                    />
                  ))}
                </div>
              </>
            )}
            {tab === 'tips' && (
              <div className="tips-grid">
                {data.tips.map((tip) => (
                  <section className="panel" key={tip.item_id}>
                    <h3>{tip.title}</h3>
                    <p>{tip.statement}</p>
                    <SourceChip source={tip.source} />
                    <Feedback id={tip.item_id} />
                  </section>
                ))}
              </div>
            )}
            {tab === 'after' && <AfterEvent event={data} onSaved={event.reload} />}
            <ErrorNotice message={action.error} />
            {data.agent_run && <AgentSteps run={data.agent_run} folded />}
            {data.status === 'planned' && !data.plan_outdated && hasFeature('approve_plans') && (
              <ApproveBar
                title={
                  (data.before_approval ?? []).length > 0
                    ? 'Answer the open points above before approving.'
                    : "Ready for your cabinet's approval."
                }
                description={
                  api.mode === 'demo'
                    ? 'Demo approval updates this workspace only. No Google Calendar is changed.'
                    : 'Approving adds the plan’s tasks to your club calendar.'
                }
                pending={action.pending}
                blocked={(data.before_approval ?? []).length > 0}
                onChanges={() => setEditing(true)}
                onApprove={async () => {
                  const result = await action.run(() => api.approvePlan(id, data.revision));
                  if (result.ok) {
                    notify(
                      api.mode === 'demo'
                        ? 'Plan approved in the demo. No external calendar was changed.'
                        : 'Plan approved.',
                    );
                    reloaded();
                  }
                }}
              />
            )}
            {data.approved_at && data.status === 'approved' && (
              <ApproveBar
                title=""
                description={`${formatDate(data.approved_at, true)} · this revision is approved.`}
                approvedBy={
                  members.value?.find((member) => member.member_id === data.approved_by)?.name ??
                  data.approved_by
                }
              />
            )}
            {editing && (
              <EditEvent
                event={data}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  reloaded();
                }}
              />
            )}
            {hasFeature('approve_plans') &&
              ['draft', 'planned', 'approved', 'cancelled'].includes(data.status) && (
                <div className="form-actions">
                  {data.status === 'approved' ? (
                    <button className="button" onClick={() => setCalling('cancel')}>
                      Cancel event
                    </button>
                  ) : (
                    <button className="button" onClick={() => setCalling('delete')}>
                      Delete event
                    </button>
                  )}
                </div>
              )}
            <Modal
              open={calling !== null}
              title={calling === 'cancel' ? 'Cancel this event?' : 'Delete this event?'}
              onClose={() => setCalling(null)}
            >
              <p>
                {calling === 'cancel'
                  ? 'The event and its tasks are removed from your club calendar, and the cabinet stops getting reminders. You can delete it afterwards.'
                  : 'The event, its plan and its tasks are removed for good. Nothing is sent to your calendar.'}
              </p>
              <ErrorNotice message={action.error} />
              <div className="form-actions">
                <button
                  className="button primary"
                  disabled={action.pending}
                  onClick={async () => {
                    const result = await action.run(async () => {
                      if (calling === 'cancel') await api.cancelEvent(id);
                      else await api.deleteEvent(id);
                    });
                    if (!result.ok) return;
                    const deleted = calling === 'delete';
                    setCalling(null);
                    notify(deleted ? 'Event deleted.' : 'Event cancelled.');
                    if (deleted) navigate('/events');
                    else reloaded();
                  }}
                >
                  {calling === 'cancel' ? 'Cancel event' : 'Delete event'}
                </button>
                <button className="button" onClick={() => setCalling(null)}>
                  Keep event
                </button>
              </div>
            </Modal>
            <Modal open={rebuild} title="Rebuild this plan?" onClose={() => setRebuild(false)}>
              <p>
                The agent will re-check the changed details. This starts a new AI run, with a cost
                limit of $0.05.
              </p>
              <p>Your saved draft stays available. The new plan needs your approval.</p>
              <ErrorNotice message={action.error} />
              <div className="form-actions">
                <button
                  className="button primary"
                  disabled={action.pending}
                  onClick={async () => {
                    const result = await action.run(() => api.rebuild(id));
                    if (result.ok)
                      navigate(`/events/new?run=${encodeURIComponent(result.value.run_id)}`);
                  }}
                >
                  {action.pending ? 'Starting…' : 'Rebuild plan'}
                </button>
                <button className="button" onClick={() => setRebuild(false)}>
                  Cancel
                </button>
              </div>
            </Modal>
          </>
        )}
      </Resource>
    </>
  );
}
