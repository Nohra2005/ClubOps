import { calendarTitle } from '../calendarTitle';
import GoogleConnectionPanel from '../components/GoogleConnectionPanel';
import { useState } from 'react';
import { Link } from 'react-router';
import {
  ArrowUpRight,
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  Circle,
  Link2,
} from 'lucide-react';
import { useApp } from '../AppContext';
import { DEMO_TODAY } from '../api/fixtures';
import { roleLabels, type CalendarItem } from '../api/types';
import {
  PageHeading,
  ErrorNotice,
  FilterTabs,
  Modal,
  Resource,
  StatusBadge,
} from '../components/ui';
import { useAction, useResource } from '../hooks';
import { formatDate, todayInBeirut } from '../lib';

/** Items an approved plan queued that have not reached Google yet, with Google's reason (F-526). */
function SyncWaiting() {
  const { api, hasFeature } = useApp();
  const sync = useResource(() => api.calendarSync(), [api]);
  const action = useAction();
  const status = sync.value;
  if (!status || status.waiting === 0) return null; // no access or nothing waiting: nothing to say
  return (
    <section className="panel" role="status" aria-label="Calendar items waiting">
      <p>
        <strong>
          {status.waiting} item{status.waiting === 1 ? '' : 's'} waiting to reach Google Calendar.
        </strong>
        {status.problem && <> Reason: {status.problem}</>}
      </p>
      {hasFeature('approve_plans') && (
        <div className="form-actions">
          <button
            className="button"
            disabled={action.pending}
            onClick={async () => {
              if ((await action.run(() => api.retryCalendarSync())).ok) sync.reload();
            }}
          >
            {action.pending ? 'Retrying\u2026' : 'Retry now'}
          </button>
        </div>
      )}
      <ErrorNotice message={action.error} />
    </section>
  );
}

export default function Calendar() {
  const { api, me, hasFeature, isPresident, refresh } = useApp();
  const canEdit = hasFeature('tasks');
  const today = api.mode === 'demo' ? DEMO_TODAY : todayInBeirut();
  const [month, setMonth] = useState(today.slice(0, 7));
  const [filter, setFilter] = useState('mine');
  const [selected, setSelected] = useState<CalendarItem>();
  const data = useResource(() => api.calendar(month), [api, month]);
  const action = useAction();
  const [year, monthNumber] = month.split('-').map(Number);
  const start = new Date(year, monthNumber - 1, 1);
  const offset = (start.getDay() + 6) % 7;
  const length = new Date(year, monthNumber, 0).getDate();
  const slots = Math.ceil((offset + length) / 7) * 7;
  const items = (data.value?.items ?? []).filter(
    (item) =>
      item.status !== 'cancelled' &&
      (filter === 'all' ||
        item.kind === 'event' ||
        item.owner_role === me.role ||
        (item.owner_role === 'all_cabinet' && !['member', 'adviser'].includes(me.role))),
  );
  const move = (amount: number) => {
    const next = new Date(year, monthNumber - 1 + amount, 1);
    setMonth(`${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, '0')}`);
  };
  return (
    <>
      <PageHeading
        title="Calendar"
        action={
          api.mode === 'demo' &&
          (data.value?.connected ? (
            <span className="calendar-sync">
              <Check size={13} />
              {api.mode === 'demo' ? 'Demo sync ready' : 'Calendar connected'}
            </span>
          ) : isPresident ? (
            <Link to="/settings#calendar" className="calendar-sync not-connected">
              <Link2 size={13} /> Not connected · connect Google
            </Link>
          ) : (
            <span className="calendar-sync not-connected">Google is not connected</span>
          ))
        }
      />
      <div className="calendar-connections">
        <GoogleConnectionPanel service="calendar" />
        {api.mode === 'http' && me.role !== 'adviser' && <SyncWaiting />}
      </div>
      <div className="calendar-toolbar">
        <div className="month-switch">
          <button className="icon-button" aria-label="Previous month" onClick={() => move(-1)}>
            <ChevronLeft size={18} />
          </button>
          <h2>{start.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}</h2>
          <button className="icon-button" aria-label="Next month" onClick={() => move(1)}>
            <ChevronRight size={18} />
          </button>
          <button className="button small" onClick={() => setMonth(today.slice(0, 7))}>
            Today
          </button>
        </div>
        <FilterTabs
          value={filter}
          onChange={setFilter}
          label="Calendar task filter"
          options={[
            { value: 'all', label: 'All' },
            { value: 'mine', label: 'My tasks' },
          ]}
        />
      </div>
      <Resource loading={data.loading} error={data.error} retry={data.reload}>
        <section className="calendar-panel" aria-label="Club calendar">
          <div className="calendar-weekdays">
            {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day) => (
              <span key={day}>{day}</span>
            ))}
          </div>
          <div className="calendar-grid">
            {Array.from({ length: slots }, (_, i) => {
              const day = i - offset + 1;
              const date = `${month}-${String(day).padStart(2, '0')}`;
              const outside = day < 1 || day > length;
              return (
                <div
                  className={`calendar-day${outside ? ' outside' : ''}${date === today ? ' today' : ''}`}
                  key={i}
                >
                  {!outside && (
                    <>
                      <span className="day-number">{day}</span>
                      {items.some((item) => item.date === date) && (
                        <span className="calendar-day-marker" aria-hidden="true" />
                      )}
                      <div className="day-items">
                        {items
                          .filter((item) => item.date === date)
                          .map((item) => (
                            <button
                              className={`calendar-item calendar-${item.kind}${item.status === 'done' ? ' calendar-done' : ''}`}
                              key={item.item_id}
                              onClick={() => setSelected(item)}
                              aria-label={`${calendarTitle(item)}, ${formatDate(item.date)}`}
                              title={calendarTitle(item)}
                            >
                              {item.kind === 'task' &&
                                (item.status === 'done' ? (
                                  <Check size={8} />
                                ) : (
                                  <Circle size={6} fill="currentColor" />
                                ))}
                              <span>{calendarTitle(item)}</span>
                            </button>
                          ))}
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </section>
        {items.length > 0 && (
          <section className="calendar-agenda" aria-label="Calendar agenda">
            <h3>This month</h3>
            {[...items]
              .sort((a, b) => a.date.localeCompare(b.date))
              .map((item) => (
                <button
                  key={item.item_id}
                  className={`calendar-agenda-item calendar-${item.kind}${item.status === 'done' ? ' calendar-done' : ''}`}
                  onClick={() => setSelected(item)}
                  aria-label={`${calendarTitle(item)}, ${formatDate(item.date)}`}
                >
                  <span>{formatDate(item.date)}</span>
                  <strong>{calendarTitle(item)}</strong>
                  <span>{item.kind === 'task' ? 'Task' : 'Event'}</span>
                </button>
              ))}
          </section>
        )}
        <div className="calendar-footer">
          <div>
            <span>
              <i className="legend-event" /> Events
            </span>
            <span>
              <i className="legend-task" /> Tasks
            </span>
          </div>
          <span>Make changes in ClubOps. Google Calendar is a copy.</span>
        </div>
        {items.length === 0 && (
          <p className="inline-note calendar-empty">
            No {filter === 'mine' ? 'tasks assigned to your role' : 'approved events or tasks'} this
            month.
          </p>
        )}
      </Resource>
      <Modal
        open={!!selected}
        title={selected ? calendarTitle(selected) : ''}
        onClose={() => setSelected(undefined)}
      >
        {selected && (
          <>
            <div className="calendar-item-detail">
              <p>
                <CalendarDays size={16} /> {formatDate(selected.date, true)}
              </p>
              <p>
                Owner:{' '}
                <strong>
                  {selected.owner_role === 'all_cabinet'
                    ? 'All cabinet'
                    : selected.owner_role === 'member'
                      ? 'Member'
                      : roleLabels[selected.owner_role]}
                </strong>
              </p>
              <StatusBadge status={selected.status === 'open' ? 'todo' : selected.status} />
              {!selected.event_id && (
                <p className="inline-note">A club-wide reminder. It is not attached to an event.</p>
              )}
            </div>
            <div className="form-actions">
              {!selected.event_id && selected.link?.startsWith('/handover/interview/') && (
                <Link className="button primary" to={selected.link}>
                  Open handover questions
                </Link>
              )}
              {selected.event_id && (
                <Link className="button" to={`/events/${encodeURIComponent(selected.event_id)}`}>
                  Open event <ArrowUpRight size={14} />
                </Link>
              )}
              {selected.kind === 'task' &&
                (selected.event_id ||
                  (api.mode === 'demo' && !selected.link?.startsWith('/handover/interview/'))) &&
                canEdit && (
                  <button
                    className="button primary"
                    disabled={action.pending}
                    onClick={async () => {
                      const result = await action.run(() =>
                        api.task(selected.task_id ?? selected.item_id, {
                          state: selected.status === 'done' ? 'todo' : 'done',
                        }),
                      );
                      if (result.ok) {
                        setSelected({
                          ...selected,
                          status: selected.status === 'done' ? 'open' : 'done',
                        });
                        data.reload();
                        refresh();
                      }
                    }}
                  >
                    {selected.status === 'done' ? 'Mark not done' : 'Mark done'}
                  </button>
                )}
            </div>
            <ErrorNotice message={action.error} />
          </>
        )}
      </Modal>
    </>
  );
}
