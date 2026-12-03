import { useRef, useState, type FormEvent } from 'react';
import { ApiError } from '../api/errors';
import type { Role } from '../api/types';
import { useApp } from '../AppContext';
import { useAction } from '../hooks';
import type { TaskRoleOption } from '../roles/taskRoles';
import { ErrorNotice } from './ui';

/** A member's own task on an event. The same request id is sent until the task is saved or changed (F-424). */
export function AddTaskForm({
  eventId,
  revision,
  defaultDue,
  options,
  approved,
  onAdded,
  onChanged,
}: {
  eventId: string;
  revision: number;
  defaultDue: string;
  options: TaskRoleOption[];
  /** The current plan is approved, so the task goes to the calendar at once. */
  approved: boolean;
  onAdded: () => void;
  /** The server says the event changed: read it again before another try. */
  onChanged: () => void;
}) {
  const { api, notify } = useApp();
  const action = useAction();
  const [title, setTitle] = useState('');
  const [due, setDue] = useState(defaultDue);
  const [chosen, setChosen] = useState<Role>();
  const request = useRef<string>(undefined);
  const owner = options.find((option) => option.value === chosen)?.value ?? options[0]?.value;
  const edit = <T,>(set: (value: T) => void, value: T) => {
    request.current = undefined; // different details are a different task
    set(value);
  };
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!owner || !title.trim()) return;
    request.current ??= crypto.randomUUID();
    const result = await action.run(async () => {
      try {
        return await api.addTask(eventId, {
          request_id: request.current!,
          revision,
          title: title.trim(),
          due,
          owner_role: owner,
        });
      } catch (error) {
        if (error instanceof ApiError && error.status === 409) onChanged();
        throw error;
      }
    });
    if (!result.ok) return;
    request.current = undefined;
    setTitle('');
    notify(approved ? 'Task added and sent to the calendar.' : 'Task added.');
    onAdded();
  }
  return (
    <form className="add-task" aria-label="Add a task" onSubmit={submit}>
      <h3>Add a task</h3>
      <p>
        {approved
          ? 'It goes to the club calendar now.'
          : 'It reaches the calendar when the plan is approved.'}
      </p>
      <ErrorNotice message={action.error} />
      <div className="add-task-fields">
        <label className="field">
          <span>Task</span>
          <input
            value={title}
            maxLength={200}
            required
            onChange={(e) => edit(setTitle, e.target.value)}
          />
        </label>
        <label className="field">
          <span>Due date</span>
          <input type="date" value={due} required onChange={(e) => edit(setDue, e.target.value)} />
        </label>
        <label className="field">
          <span>Role</span>
          <select
            value={owner ?? ''}
            required
            disabled={!options.length}
            onChange={(e) => edit(setChosen, e.target.value as Role)}
          >
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <button className="button small" disabled={action.pending || !owner || !title.trim()}>
          Add task
        </button>
      </div>
    </form>
  );
}
