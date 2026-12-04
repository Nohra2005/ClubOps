import { useEffect, useState, type FormEvent, useRef } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router';
import {
  ArrowLeft,
  Bell,
  Check,
  ChevronDown,
  CalendarDays,
  Clock3,
  Copy,
  Download,
  FileSpreadsheet,
  Edit3,
  LockKeyhole,
  MapPin,
  MessageCircle,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useApp } from '../AppContext';
import { ApiError, expenseSheetUrl } from '../api/client';
import { isUnconfirmedMutation } from '../api/errors';
import { storage } from '../api';
import { DEMO_TODAY } from '../api/fixtures';
import {
  draftLabels,
  type EventDetail as EventData,
  type ProposalAnswer,
  type DraftType,
  type Warning,
  unfilledFields,
} from '../api/types';
import { AddTaskForm } from '../components/AddTaskForm';
import { AgentSteps } from '../components/AgentSteps';
import { reminderFingerprint } from './reminderState';
import { DraftCard } from '../components/DraftCard';
import {
  EventFieldsForm,
  fieldLabels,
  planningKeys,
  validateEventFields,
} from '../components/EventFieldsForm';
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
import {
  copyText,
  downloadText,
  formatDate,
  formatTime,
  proposalLine,
  proposalSummary,
  todayInBeirut,
} from '../lib';
import { taskRoleName, taskRoleOptions } from '../roles/taskRoles';
import { LimitedTextarea } from '../components/LimitedTextarea';
import { OsaFiller } from '../osa/OsaFiller';

function EditEvent({
  event,
  approve = false,
  planless = false,
  onClose,
  onSaved,
}: {
  event: EventData;
  /** An event saved without a plan: the six planning details are required before it can be rebuilt. */
  planless?: boolean;
  /** Opened by Approve: every field is required, and saving rebuilds and approves (F-645). */
  approve?: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { api, me } = useApp();
  const navigate = useNavigate();
  const action = useAction();
  const [fields, setFields] = useState(event.fields);
  const [error, setError] = useState('');
  const [invalid, setInvalid] = useState<(keyof typeof fields)[]>([]);
  const formRef = useRef<HTMLFormElement>(null);
  const rebuildRecoveryKey = `clubops.unconfirmed-rebuild.${me.club.id}.${me.user.member_id}.${event.event_id}`;
  const [unconfirmedRebuild, setUnconfirmedRebuild] = useState(
    () => storage.getItem(rebuildRecoveryKey) === 'yes',
  );
  const [unconfirmedSave, setUnconfirmedSave] = useState(false);
  // A field the person changed is theirs; an untouched one keeps the server's tag (Default, Missing…).
  const origins = Object.fromEntries(
    (Object.keys(fields) as (keyof typeof fields)[]).map((key) => [
      key,
      fields[key] !== event.fields[key] || !event.origins?.[key]
        ? { origin: fields[key] ? 'stated' : 'missing' }
        : event.origins[key],
    ]),
  ) as EventData['origins'];
  return (
    <Modal
      open
      title={
        approve
          ? 'Fill in every detail to approve'
          : planless
            ? 'Fill in the event details'
            : 'Edit event details'
      }
      onClose={onClose}
    >
      <form
        ref={formRef}
        noValidate
        onSubmit={async (e) => {
          e.preventDefault();
          if (unconfirmedRebuild || unconfirmedSave) return;
          // Checked here, not by the browser: its one-field tooltip was easy to miss (F-715).
          const open = approve
            ? unfilledFields(fields)
            : planless
              ? planningKeys.filter((key) => !fields[key]?.trim())
              : [];
          const error = open.length
            ? `Fill in: ${open.map((key) => fieldLabels[key]).join(', ')}.`
            : validateEventFields(fields, planless);
          setError(error ?? '');
          setInvalid(open);
          if (error) {
            formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
            return;
          }
          const result = await action.run(async () => {
            try {
              await api.editEvent(event.event_id, fields);
            } catch (error) {
              if (isUnconfirmedMutation(error)) setUnconfirmedSave(true);
              throw error;
            }
            if (!approve) return '';
            storage.setItem(rebuildRecoveryKey, 'yes');
            try {
              const rebuilt = await api.rebuild(event.event_id);
              storage.setItem(rebuildRecoveryKey, '');
              setUnconfirmedRebuild(false);
              return rebuilt.run_id;
            } catch (error) {
              const uncertain = isUnconfirmedMutation(error);
              setUnconfirmedRebuild(uncertain);
              if (!uncertain) storage.setItem(rebuildRecoveryKey, '');
              throw error;
            }
          });
          if (!result.ok) return;
          // The new details need a rebuilt plan; the planning page approves it once it is ready.
          if (result.value)
            navigate(
              `/events/new?run=${encodeURIComponent(result.value)}&approve=${encodeURIComponent(event.event_id)}`,
            );
          else onSaved();
        }}
      >
        <p>
          {approve
            ? 'The OSA proposal needs every detail. Saving rebuilds the plan with them (one AI run, up to $0.05) and approves it as soon as it is ready.'
            : planless
              ? 'This event has no plan yet. Fill in the title, date, start and end time, place and audience; then you can rebuild the plan.'
              : 'Changing details creates a new revision. Review a rebuilt plan before approving it again.'}
        </p>
        <ErrorNotice message={error} />
        <EventFieldsForm
          fields={fields}
          origins={origins}
          onChange={setFields}
          requireAll={approve}
          requiredKeys={planless ? planningKeys : undefined}
          invalid={invalid}
        />
        <ErrorNotice message={action.error} />
        {(unconfirmedSave || unconfirmedRebuild) && (
          <div className="notice warning" role="status">
            <div>
              <strong>
                {unconfirmedRebuild
                  ? 'The rebuild was not confirmed.'
                  : 'The save was not confirmed.'}
              </strong>
              <p>
                Your request may already have succeeded. Check the saved plan before trying again.
              </p>
              <button type="button" className="button" onClick={onSaved}>
                Check saved plan
              </button>
            </div>
          </div>
        )}
        <div className="form-actions">
          <button
            className="button primary"
            disabled={action.pending || unconfirmedSave || unconfirmedRebuild}
          >
            {action.pending ? 'Saving…' : approve ? 'Save and approve' : 'Save details'}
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
  const { api, hasFeature, notify } = useApp();
  const canEdit = hasFeature('plan_events');
  const { id = '' } = useParams();
  const action = useAction();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(answer.value);
  // Words with a part not given still need a person (F-648).
  const open = !answer.value || answer.origin === 'missing';
  return (
    <div className={`proposal-row${open ? ' is-missing' : ''}`}>
      <span className="question-number">{answer.field_id.toUpperCase()}</span>
      <div>
        <div className="proposal-label">
          <h3>{answer.label}</h3>
          {answer.file ? (
            <span className="origin origin-missing">File · attach on the form</span>
          ) : (
            <OriginTag origin={answer.origin} />
          )}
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
              <LimitedTextarea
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
            {(answer.value || !answer.note) && (
              <p className={!answer.value ? 'missing-value' : ''}>
                {answer.value || 'Needs your input'}
              </p>
            )}
            {answer.note && <p className={open ? 'missing-value' : 'source-note'}>{answer.note}</p>}
            {answer.source ? (
              <SourceChip source={answer.source} />
            ) : (
              answer.value && <span className="source-note">Confirmed event details</span>
            )}
          </>
        )}
        <ErrorNotice message={action.error} />
      </div>
      {!editing && (
        <div className="proposal-actions">
          {!answer.file && !!answer.value.trim() && (
            <button
              type="button"
              className="icon-button"
              aria-label={`Copy ${answer.label}`}
              title="Copy answer"
              disabled={action.pending}
              onClick={async () => {
                const response = await action.run(() => copyText(answer.value));
                if (response.ok) notify('Answer copied.');
              }}
            >
              <Copy size={14} />
            </button>
          )}
          {canEdit && (answer.editable ?? api.mode === 'demo') && (
            <button
              className="icon-button"
              aria-label={`Edit ${answer.label}`}
              onClick={() => setEditing(true)}
            >
              <Edit3 size={14} />
            </button>
          )}
        </div>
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
                <LimitedTextarea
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
            onGenerate={async (instruction, tone) => {
              await api.draft(event.event_id, 'impact_report', instruction, tone);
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

export default function EventDetail() {
  const { id = '' } = useParams();
  const { api, me, hasFeature, notify, refresh } = useApp();
  const canEdit = hasFeature('plan_events');
  const [staleApproval, setStaleApproval] = useState(false);
  const [repeatWeeks, setRepeatWeeks] = useState(0);
  const [unconfirmedApproval, setUnconfirmedApproval] = useState(false);
  const rebuildRecoveryKey = `clubops.unconfirmed-rebuild.${me.club.id}.${me.user.member_id}.${id}`;
  const [unconfirmedRebuild, setUnconfirmedRebuild] = useState(
    () => storage.getItem(rebuildRecoveryKey) === 'yes',
  );
  const [separateRebuild, setSeparateRebuild] = useState(false);
  const event = useResource(
    async () => {
      const current = await api.event(id);
      if (
        !current ||
        current.event_id !== id ||
        !Number.isInteger(current.revision) ||
        current.revision < 1 ||
        !['draft', 'planned', 'approved', 'done', 'closed', 'cancelled'].includes(current.status)
      )
        throw new ApiError(
          'The current event status was not confirmed. Reload before trying again.',
          502,
        );
      setStaleApproval(false);
      setUnconfirmedApproval(false);
      if (!current.plan_outdated && ['planned', 'approved'].includes(current.status)) {
        setUnconfirmedRebuild(false);
        storage.setItem(rebuildRecoveryKey, '');
      }
      return current;
    },
    [api, id],
    true,
  );
  const members = useResource(() => api.cabinet(), [api]);
  const clubRoles = useResource(() => api.clubRoles(), [api]);
  const roleOptions = taskRoleOptions(clubRoles.value?.roles ?? []);
  const dismissedSection = useRef<HTMLElement>(null);
  const action = useAction();
  const navigate = useNavigate();
  const [search, setSearch] = useSearchParams();
  // One list: each approval is its task (D-304). An old ?tab=approvals link opens the tasks.
  const asked = search.get('tab');
  const tab = !asked || asked === 'approvals' ? 'tasks' : asked;
  // Back goes to where the person was: from a section, the event itself (its tasks, and the
  // task that opened the draft); only from the tasks does it leave for all events.
  const fromTask = search.get('from');
  const backTo =
    tab === 'tasks'
      ? '/events'
      : `/events/${encodeURIComponent(id)}${fromTask ? `?task=${encodeURIComponent(fromTask)}` : ''}`;
  const focusTask = tab === 'tasks' ? search.get('task') : null;
  const [editing, setEditing] = useState<false | 'edit' | 'approve'>(false);
  const [rebuild, setRebuild] = useState(false);
  const [askedDetails, setAskedDetails] = useState(false);
  const [calling, setCalling] = useState<'cancel' | 'delete' | null>(null);
  const data = event.value?.event_id === id ? event.value : undefined;
  // Saved without a plan (the day was never given): no tasks yet, so it is not planned (F-715).
  const notPlanned = !!data && data.status === 'draft' && data.task_count === 0;
  const needsDetails = notPlanned && planningKeys.some((key) => !data.fields[key]?.trim());
  useEffect(() => {
    // The form opens by itself once, so the first thing seen is what is missing.
    if (needsDetails && canEdit && !askedDetails) {
      setAskedDetails(true);
      setEditing('edit');
    }
  }, [needsDetails, canEdit, askedDetails]);
  const draftPreferenceKey = JSON.stringify([
    'clubops-shown-drafts-v1',
    api.mode,
    me.club.id,
    me.user.member_id,
    id,
  ]);
  const [draftPreferences, setDraftPreferences] = useState<Record<string, DraftType[]>>({});
  let savedDrafts: DraftType[] = [];
  try {
    const value: unknown = JSON.parse(storage.getItem(draftPreferenceKey) ?? '[]');
    if (Array.isArray(value))
      savedDrafts = value.filter(
        (item): item is DraftType => typeof item === 'string' && item in draftLabels,
      );
  } catch {
    /* Ignore damaged display preferences. */
  }
  const shownDrafts = draftPreferences[draftPreferenceKey] ?? savedDrafts;
  const showDraft = (type: DraftType) => {
    const next = [...shownDrafts, type];
    storage.setItem(draftPreferenceKey, JSON.stringify(next));
    setDraftPreferences((current) => ({ ...current, [draftPreferenceKey]: next }));
  };
  // One WhatsApp card: the announcement before the event, the reminder close to it (toggle).
  const [whatsappKind, setWhatsappKind] = useState<'announcement' | 'reminder'>('announcement');
  const hiddenDrafts = (data?.hidden_drafts ?? []).filter((h) => !shownDrafts.includes(h.type));
  const tasksShown = !!data && tab === 'tasks';
  useEffect(() => {
    // Back from a draft lands on the task that opened it, not the top of the page.
    if (tasksShown && focusTask)
      document.getElementById(`task-${focusTask}`)?.scrollIntoView?.({ block: 'center' });
  }, [tasksShown, focusTask]);
  const reloaded = () => {
    event.reload();
    refresh();
  };
  return (
    <>
      <Link to={backTo} className="back-link">
        <ArrowLeft size={14} /> {tab === 'tasks' ? 'All events' : 'Back to event'}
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
              description={`${formatDate(data.start, true)} · ${formatTime(data.start)}–${formatTime(data.end)} · ${data.venue}`}
              action={
                <div className="event-heading-actions">
                  <StatusBadge status={data.status} />
                  {api.mode === 'demo' && (
                    <Link
                      className="button"
                      to={`/chat?event=${encodeURIComponent(data.event_id)}&new=1`}
                    >
                      <MessageCircle size={14} /> Event chat
                    </Link>
                  )}
                  {canEdit && (
                    <button className="button" onClick={() => setEditing('edit')}>
                      <Edit3 size={13} /> Edit details
                    </button>
                  )}
                </div>
              }
            />
            <div className="event-facts">
              <span>
                <CalendarDays size={14} />
                {data.start ? formatDate(data.start) : 'Day not set'}
              </span>
              <span>
                <Clock3 size={14} />
                {formatTime(data.start)}
              </span>
              <span>
                <MapPin size={14} />
                {data.venue}
              </span>
              {data.status === 'approved' && data.approved_at && (
                <span>
                  <Check size={14} />
                  <span>
                    {data.approved_by && (
                      <span>
                        Approved by{' '}
                        {members.value?.find(
                          (member) =>
                            member.member_id === data.approved_by ||
                            (api.mode === 'demo' && member.name === data.approved_by),
                        )?.name ?? 'a cabinet approver (name unavailable)'}
                      </span>
                    )}{' '}
                    {data.approved_by ? 'on' : 'Approved on'} {formatDate(data.approved_at, true)}
                  </span>
                </span>
              )}
              <span className="event-facts-right">
                {data.tasks_done} of {data.task_count} tasks done
              </span>
            </div>
            {notPlanned && (
              <div className="notice warning" role="status">
                <RefreshCw size={17} />
                <div>
                  <strong>Not planned yet.</strong>
                  <p>
                    {needsDetails
                      ? 'This event has no plan because some details are missing. Fill them in, then rebuild the plan.'
                      : 'This event has no plan yet. Rebuild it to get tasks, drafts and approvals.'}
                  </p>
                  {canEdit &&
                    (needsDetails ? (
                      <button className="button small" onClick={() => setEditing('edit')}>
                        Fill in details
                      </button>
                    ) : (
                      <button
                        className="button small"
                        onClick={() => setRebuild(true)}
                        disabled={action.pending}
                      >
                        Rebuild plan
                      </button>
                    ))}
                </div>
              </div>
            )}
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
                    <button className="button small" onClick={() => setEditing('edit')}>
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
            {!!data.plan_notes?.length && (
              <section className="panel" aria-label="Plan notes">
                <h2>Plan notes</h2>
                <ul>
                  {data.plan_notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
                {canEdit && (
                  <p>
                    To answer an unconfirmed point, use Edit details or Request changes, then review
                    the updated plan.
                  </p>
                )}
              </section>
            )}
            <FilterTabs
              value={tab}
              onChange={(tab) => setSearch({ tab })}
              label="Event sections"
              options={[
                { value: 'tasks', label: 'Tasks', count: data.tasks.length },
                { value: 'proposal', label: 'Proposal' },
                { value: 'drafts', label: 'Drafts' },
                { value: 'tips', label: 'Tips' },
                { value: 'after', label: 'After the event' },
              ]}
            />
            {tab === 'tasks' && (
              <>
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h2>A clear next step.</h2>
                      <p>
                        Tasks are assigned by role, so they stay with the club. A task from a rule
                        links its source.
                      </p>
                    </div>
                    {!!data.dismissed_tasks?.length && (
                      <button
                        type="button"
                        className="button small"
                        onClick={() => {
                          dismissedSection.current?.scrollIntoView({ block: 'nearest' });
                          dismissedSection.current?.focus();
                        }}
                      >
                        {data.dismissed_tasks.length} marked not needed
                      </button>
                    )}
                  </div>
                  {clubRoles.error && (
                    <ErrorNotice
                      message="Could not load your club's roles, so owners can't be changed yet."
                      retry={clubRoles.reload}
                    />
                  )}
                  {event.error && (
                    <ErrorNotice
                      message="Could not refresh the event. Your displayed information may be out of date."
                      retry={event.reload}
                    />
                  )}
                  <ErrorNotice
                    message={staleApproval || unconfirmedApproval ? undefined : action.error}
                  />
                  <div className="task-list">
                    {[...data.tasks]
                      .sort((a, b) => a.due.localeCompare(b.due))
                      .map((task) => (
                        <div
                          id={`task-${task.task_id}`}
                          className={`task-row${task.state === 'done' ? ' task-done' : ''}`}
                          key={task.task_id}
                        >
                          {hasFeature('tasks') ? (
                            <input
                              type="checkbox"
                              aria-label={`Mark ${task.title} done`}
                              checked={task.state === 'done'}
                              disabled={
                                action.pending ||
                                !['approved', 'done', 'closed'].includes(data.status) ||
                                data.plan_outdated
                              }
                              title={
                                data.status === 'planned' ||
                                data.status === 'draft' ||
                                data.plan_outdated
                                  ? 'Approve the current plan before completing tasks.'
                                  : undefined
                              }
                              onChange={async (e) => {
                                const result = await action.run(() =>
                                  api.task(task.task_id, {
                                    state: e.target.checked
                                      ? 'done'
                                      : task.too_late ||
                                          task.due <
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
                            {task.manual && <span className="inline-note">Added by cabinet</span>}
                            {task.too_late && task.state !== 'done' && (
                              <span className="overdue-note">
                                Too late: ask OSA for an exception
                                {task.missed_deadline &&
                                  ` (was due ${formatDate(task.missed_deadline)})`}
                              </span>
                            )}
                            {task.draft_type && (
                              <button
                                type="button"
                                className="link-button"
                                onClick={() =>
                                  setSearch({
                                    tab: task.draft_type === 'impact_report' ? 'after' : 'drafts',
                                    from: task.task_id,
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
                          <div className="task-actions">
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
                                disabled={action.pending || !roleOptions.length}
                              >
                                {!roleOptions.some((o) => o.value === task.owner_role) && (
                                  <option value={task.owner_role} disabled>
                                    {taskRoleName(roleOptions, task.owner_role)}
                                    {roleOptions.length ? ' (not a role in your club)' : ''}
                                  </option>
                                )}
                                {roleOptions.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <span className="role-label">
                                {taskRoleName(roleOptions, task.owner_role)}
                              </span>
                            )}
                            {hasFeature('tasks') && (
                              <button
                                type="button"
                                className="task-dismiss"
                                aria-label={`Not needed for this event: ${task.title}`}
                                title="Not needed for this event"
                                disabled={action.pending}
                                onClick={async () => {
                                  const result = await action.run(() =>
                                    api.task(task.task_id, { needed: false }),
                                  );
                                  if (result.ok) {
                                    notify('Task moved to Marked not needed. Restore it below.');
                                    reloaded();
                                  }
                                }}
                              >
                                ✕
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                  </div>
                  {!!data.dismissed_tasks?.length && (
                    <section
                      className="dismissed-tasks"
                      aria-label="Marked not needed"
                      ref={dismissedSection}
                      tabIndex={-1}
                    >
                      <h3>Marked not needed ({data.dismissed_tasks.length})</h3>
                      <p>
                        These are left out of your plan. Restore brings one back with the same owner
                        and progress.
                      </p>
                      <ul>
                        {data.dismissed_tasks.map((task) => (
                          <li key={task.task_id}>
                            <div className="dismissed-task">
                              <span>{task.title}</span>
                              <small>
                                {taskRoleName(roleOptions, task.owner_role)} · due{' '}
                                {formatDate(task.due)} ·{' '}
                                {task.state === 'done' ? 'done' : 'not done'}
                              </small>
                            </div>
                            {task.source && <SourceChip source={task.source} />}
                            {hasFeature('tasks') && (
                              <button
                                type="button"
                                className="button small"
                                aria-label={`Restore ${task.title}`}
                                disabled={action.pending}
                                onClick={async () => {
                                  const result = await action.run(() =>
                                    api.task(task.task_id, { needed: true }),
                                  );
                                  if (result.ok) {
                                    notify('Task restored.');
                                    reloaded();
                                  }
                                }}
                              >
                                Restore
                              </button>
                            )}
                          </li>
                        ))}
                      </ul>
                    </section>
                  )}
                  {hasFeature('tasks') && data.status !== 'cancelled' && (
                    <AddTaskForm
                      key={data.event_id}
                      eventId={data.event_id}
                      revision={data.revision}
                      defaultDue={
                        data.start.slice(0, 10) ||
                        (api.mode === 'demo' ? DEMO_TODAY : todayInBeirut())
                      }
                      options={roleOptions}
                      approved={data.status === 'approved' && !data.plan_outdated}
                      onAdded={reloaded}
                      onChanged={event.reload}
                    />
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
                    <p>{proposalSummary(data.proposal)}</p>
                  </div>
                  <div className="compact-actions">
                    <button
                      className="button small"
                      onClick={() =>
                        downloadText(
                          `${data.event_id}-proposal.txt`,
                          data.proposal.map(proposalLine).join('\n\n'),
                        )
                      }
                    >
                      <Download size={12} /> Download text
                    </button>
                  </div>
                </div>
                <OsaFiller eventId={data.event_id} />
                {api.mode === 'demo' && (
                  <p className="inline-note">
                    Use sample information in this demo. This draft is never submitted to OSA.
                  </p>
                )}
                {api.mode === 'http' && (
                  <p className="inline-note">
                    Fill or fix an answer here, then use the extension or copy individual answers
                    into the OSA form. Attach files and submit on the form yourself. An answer typed
                    here changes only this draft; to change the event itself, use Edit details and
                    rebuild the plan.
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
                <p className="inline-note draft-intro">
                  AI writes a draft only when you click. Nothing is sent until you copy or open it.
                </p>
                {hiddenDrafts.length > 0 && (
                  <details className="not-needed">
                    <summary>Not needed for this event ({hiddenDrafts.length})</summary>
                    {hiddenDrafts.map((h) => (
                      <p key={h.type}>
                        <strong>{draftLabels[h.type]}</strong>: not needed because{' '}
                        {h.why.replace(/\.$/, '').replace(/^./, (c) => c.toLowerCase())}.{' '}
                        <button
                          type="button"
                          className="link-button"
                          aria-label={`Show the ${draftLabels[h.type].toLowerCase()} anyway`}
                          onClick={() => showDraft(h.type)}
                        >
                          Show anyway
                        </button>
                      </p>
                    ))}
                  </details>
                )}
                <div className="draft-grid">
                  {(['announcement', 'sponsor_email', 'instagram', 'expense'] as DraftType[])
                    .filter((type) => !hiddenDrafts.some((h) => h.type === type))
                    .map((type) =>
                      type === 'expense' ? (
                        <section className="draft-card" key={type}>
                          <div className="draft-heading">
                            <span className="draft-type-icon">
                              <FileSpreadsheet size={17} />
                            </span>
                            <div className="draft-title">
                              <h3>{draftLabels.expense}</h3>
                              <span className="draft-label">AUB's own sheet · not sent</span>
                            </div>
                          </div>
                          <p className="draft-placeholder">
                            The club, event and date are filled in. Add the items, prices and
                            retailers, then submit it as usual.
                          </p>
                          {api.mode === 'demo' ? (
                            <p className="draft-hint">The download works on the live app.</p>
                          ) : (
                            hasFeature('drafts') && (
                              <div className="draft-actions">
                                <a className="button small" href={expenseSheetUrl(id)} download>
                                  <Download size={13} /> Download the expense sheet
                                </a>
                              </div>
                            )
                          )}
                        </section>
                      ) : (
                        <DraftCard
                          key={type}
                          type={type === 'announcement' ? whatsappKind : type}
                          switcher={
                            type === 'announcement' && (
                              <FilterTabs
                                label="WhatsApp message type"
                                value={whatsappKind}
                                options={[
                                  { value: 'announcement', label: 'Announcement' },
                                  { value: 'reminder', label: 'Reminder' },
                                ]}
                                onChange={setWhatsappKind}
                              />
                            )
                          }
                          draft={data.drafts[type === 'announcement' ? whatsappKind : type]}
                          canEdit={hasFeature('drafts')}
                          onGenerate={async (instruction, tone) => {
                            await api.draft(
                              id,
                              type === 'announcement' ? whatsappKind : type,
                              instruction,
                              tone,
                            );
                            event.reload();
                          }}
                          onSave={async (text) => {
                            await api.saveDraft(
                              id,
                              type === 'announcement' ? whatsappKind : type,
                              text,
                            );
                            event.reload();
                          }}
                        />
                      ),
                    )}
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
            <ErrorNotice
              message={
                staleApproval
                  ? 'This plan changed in another session. Load the latest revision and review it before approving.'
                  : unconfirmedApproval
                    ? 'Approval was not confirmed. It may already have succeeded. Load the latest revision before trying again.'
                    : action.error
              }
              retryLabel="Load latest revision"
              retry={
                staleApproval || unconfirmedApproval
                  ? () => {
                      action.clearError();
                      event.reload();
                    }
                  : undefined
              }
            />
            {data.agent_run && <AgentSteps run={data.agent_run} folded />}
            {data.status === 'planned' && !data.plan_outdated && hasFeature('approve_plans') && (
              <ApproveBar
                title={
                  data.fields.title
                    ? "Ready for your cabinet's approval."
                    : 'Add the event’s title before approving.'
                }
                description={
                  !data.fields.title
                    ? 'The plan has no title yet. Press Request changes, fill in the title, then rebuild the plan.'
                    : unfilledFields(data.fields).length
                      ? `${unfilledFields(data.fields).length} event details are still open. Approve asks for them first.`
                      : api.mode === 'demo'
                        ? 'Demo approval updates this workspace only. No Google Calendar is changed.'
                        : 'Approving adds the plan’s tasks to your club calendar.'
                }
                pending={action.pending}
                blocked={
                  staleApproval || unconfirmedApproval || event.loading || !data.fields.title
                }
                onChanges={() => setEditing('edit')}
                repeatWeeks={repeatWeeks}
                onRepeatWeeks={api.mode === 'demo' ? undefined : setRepeatWeeks}
                onApprove={async () => {
                  // The proposal needs every detail: an open one opens the box instead (F-645).
                  if (unfilledFields(data.fields).length) {
                    setEditing('approve');
                    return;
                  }
                  const result = await action.run(async () => {
                    try {
                      return await api.approvePlan(id, data.revision, repeatWeeks);
                    } catch (error) {
                      if (error instanceof ApiError && error.status === 409) setStaleApproval(true);
                      else if (isUnconfirmedMutation(error)) setUnconfirmedApproval(true);
                      throw error;
                    }
                  });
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
            {editing && (
              <EditEvent
                event={data}
                approve={editing === 'approve'}
                planless={needsDetails}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  reloaded();
                  // The details are in: offer the rebuild at once (F-715).
                  if (needsDetails) setRebuild(true);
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
              {unconfirmedRebuild && (
                <div className="notice warning">
                  <div>
                    <strong>The previous rebuild was not confirmed.</strong>
                    <p>
                      It may still be running or already saved. Check the saved plan before starting
                      another run.
                    </p>
                    <button
                      className="button"
                      onClick={() => {
                        action.clearError();
                        setRebuild(false);
                        event.reload();
                      }}
                    >
                      Check saved plan
                    </button>
                    <label className="check-line">
                      <input
                        type="checkbox"
                        checked={separateRebuild}
                        onChange={(e) => setSeparateRebuild(e.target.checked)}
                      />
                      I want a separate rebuild even if the previous run exists, with another
                      allowance of up to $0.05.
                    </label>
                  </div>
                </div>
              )}
              <div className="form-actions">
                <button
                  className="button primary"
                  disabled={action.pending || (unconfirmedRebuild && !separateRebuild)}
                  onClick={async () => {
                    if (unconfirmedRebuild && !separateRebuild) return;
                    storage.setItem(rebuildRecoveryKey, 'yes');
                    setSeparateRebuild(false);
                    const result = await action.run(async () => {
                      try {
                        return await api.rebuild(id);
                      } catch (error) {
                        const unconfirmed = isUnconfirmedMutation(error);
                        setUnconfirmedRebuild(unconfirmed);
                        if (!unconfirmed) storage.setItem(rebuildRecoveryKey, '');
                        throw error;
                      }
                    });
                    if (result.ok) {
                      storage.setItem(rebuildRecoveryKey, '');
                      setUnconfirmedRebuild(false);
                      navigate(`/events/new?run=${encodeURIComponent(result.value.run_id)}`);
                    }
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
