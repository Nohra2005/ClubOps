import SectionTabs from '../components/SectionTabs';
import { useState } from 'react';
import { Link } from 'react-router';
import { ArrowUpRight, CalendarDays, Check, Flag, MapPin, Plus } from 'lucide-react';
import { useApp } from '../AppContext';
import { roleLabels, type EventSummary, type LateTask } from '../api/types';
import { PageHeading, EmptyState, Resource, StatusBadge } from '../components/ui';
import { useResource } from '../hooks';
import { formatDate, formatTime } from '../lib';
import TermArrival from '../turnover/TermArrival';
import { activePlanKey, readActivePlan } from './NewEvent';

function HandoverNotice() {
  const { api, me } = useApp();
  const interview = useResource(
    () => api.handoverInterview(me.role, me.club.id, me.user.member_id),
    [api, me.role, me.club.id, me.user.member_id],
  );
  if (interview.value?.status !== 'questions') return null;
  return (
    <section className="panel" aria-label="Your handover is waiting">
      <h2>Your handover is waiting</h2>
      <p>
        The president has prepared questions for you. Send your answers before the next cabinet is
        activated.
      </p>
      <Link
        className="button primary"
        to={`/handover/interview/${me.role}?member=${encodeURIComponent(me.user.member_id)}`}
      >
        Answer your handover
      </Link>
    </section>
  );
}

function EventCard({ event }: { event: EventSummary }) {
  // An event saved before the cabinet gave its day has no start (F-626).
  const day = event.start ? new Date(event.start).getDate() : '?';
  const month = event.start
    ? new Date(event.start).toLocaleDateString('en-GB', { month: 'short' })
    : 'Day';
  return (
    <Link
      to={`/events/${encodeURIComponent(event.event_id)}`}
      className={`event-card${event.status === 'closed' ? ' event-past' : ''}`}
    >
      <div className="event-card-main">
        <div className="event-date" aria-hidden="true">
          <span>{month}</span>
          <strong>{day}</strong>
        </div>
        <div>
          <h3>{event.title}</h3>
          <p>
            <MapPin size={14} aria-hidden="true" />
            {event.venue || 'Venue not set'}
          </p>
          <p>
            <CalendarDays size={14} aria-hidden="true" />
            {event.start
              ? `${formatDate(event.start)} · ${formatTime(event.start)}`
              : 'Day not set'}
          </p>
        </div>
        <StatusBadge status={event.status} />
      </div>
      <div className="event-card-bottom">
        <div className="task-progress">
          <div className="progress-track">
            <span
              style={{ width: `${(event.tasks_done / Math.max(1, event.task_count)) * 100}%` }}
            />
          </div>
          <span>
            {event.tasks_done} of {event.task_count} tasks done
          </span>
        </div>
        {event.overdue_tasks > 0 && (
          <span className="overdue-note">
            <i />
            {event.overdue_tasks} overdue
          </span>
        )}
        <ArrowUpRight size={17} aria-hidden="true" />
      </div>
    </Link>
  );
}

/** Late tasks: owner, task, event and days late. The owner and the president also get a calendar note (D-282). */
function LateTasks({ tasks }: { tasks: LateTask[] }) {
  if (tasks.length === 0) return null;
  return (
    <section className="late-tasks" aria-label="Late tasks">
      <h2>Late tasks</h2>
      <ul>
        {tasks.map((t) => (
          <li key={t.task_id}>
            <Link to={`/events/${encodeURIComponent(t.event_id)}`}>
              <span className="late-task-details">
                <strong>{t.title}</strong>
                <span>
                  {roleLabels[t.owner_role] ?? t.owner_role} · {t.event}
                </span>
              </span>
              <span className="overdue-note">
                <i />
                {t.too_late
                  ? 'Too late: ask OSA for an exception'
                  : `${t.days_late} day${t.days_late === 1 ? '' : 's'} late`}
              </span>
              <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Events() {
  const { api, me, hasFeature } = useApp();
  const canEdit = hasFeature('plan_events');
  const activePlan = readActivePlan(activePlanKey(me.club.id, me.user.member_id));
  const events = useResource(() => api.events(), [api]);
  const late = useResource(() => api.lateTasks(), [api]);
  const [filter, setFilter] = useState('all');
  const list = events.value ?? [];
  const groups = [
    {
      value: 'upcoming',
      label: 'Upcoming',
      events: list.filter((e) => !['done', 'closed', 'cancelled'].includes(e.status)),
    },
    {
      value: 'followup',
      label: 'Needs after-event form',
      events: list.filter((e) => e.status === 'done'),
    },
    {
      value: 'past',
      label: 'Past',
      events: list.filter((e) => e.status === 'closed'),
    },
    {
      value: 'cancelled',
      label: 'Cancelled',
      events: list.filter((e) => e.status === 'cancelled'),
    },
  ];
  const visibleGroups = groups.filter((group) =>
    filter === 'all' ? group.events.length > 0 : group.value === filter,
  );
  return (
    <>
      <PageHeading
        title="Events"
        action={
          canEdit && (
            <Link to="/events/new" className="button primary">
              <Plus size={15} /> Plan an event
            </Link>
          )
        }
      />
      {canEdit && activePlan.run && (
        <div className="notice" role="status">
          <div className="active-plan-notice">
            <strong>A plan is in progress.</strong>
            <Link
              to={`/events/new?run=${encodeURIComponent(activePlan.run)}${activePlan.approve ? `&approve=${encodeURIComponent(activePlan.approve)}` : ''}`}
              className="button small"
            >
              Continue planning
            </Link>
          </div>
        </div>
      )}
      {me.role !== 'adviser' && <HandoverNotice />}
      <TermArrival events={events} />
      <div className="events-overview">
        <div>
          <span className="overview-icon">
            <CalendarDays size={17} />
          </span>
          <strong>{groups[0].events.length}</strong>
          <span>upcoming events</span>
        </div>
        <div>
          <span className="overview-icon amber">
            <Flag size={17} />
          </span>
          <strong>{list.filter((e) => e.overdue_tasks > 0).length}</strong>
          <span>with overdue tasks</span>
        </div>
        <Link to="/review" className="button events-review-link">
          <Check size={17} aria-hidden="true" />
          Review ({me.counts.review})
          <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
      </div>
      <LateTasks tasks={late.value ?? []} />
      <div className="events-list-toolbar">
        <SectionTabs
          value={filter}
          label="Filter events"
          onChange={setFilter}
          options={[
            { value: 'all', label: 'All events', count: list.length },
            ...groups.map((g) => ({
              value: g.value,
              label: g.value === 'followup' ? 'Follow-up' : g.label,
              count: g.events.length,
            })),
          ]}
        />
      </div>
      <Resource loading={events.loading} error={events.error} retry={events.reload}>
        {list.length === 0 ? (
          <EmptyState
            title="No events yet."
            description={canEdit ? undefined : 'Planned events will appear here.'}
            action={
              canEdit && (
                <Link to="/events/new" className="button primary">
                  <Plus size={14} /> Plan an event
                </Link>
              )
            }
          />
        ) : (
          visibleGroups.map((group) => (
            <section className="event-group" key={group.value}>
              <div className="group-heading">
                <h2>
                  {group.label}
                  <span>{group.events.length}</span>
                </h2>
              </div>
              {group.events.length ? (
                <div className="event-grid">
                  {group.events.map((event) => (
                    <EventCard key={event.event_id} event={event} />
                  ))}
                </div>
              ) : (
                <EmptyState title="No events in this view." />
              )}
            </section>
          ))
        )}
      </Resource>
    </>
  );
}
