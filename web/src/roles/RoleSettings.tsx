import { useState } from 'react';
import { useApp } from '../AppContext';
import { useAction, useResource } from '../hooks';
import { ErrorNotice, Modal, Resource } from '../components/ui';
import { roleLabels, type Role, type ClubFeature } from '../api/types';
import { featureLabels, type ClubRole } from './model';

export default function RoleSettings({ onChanged }: { onChanged: () => void }) {
  const { api, refresh } = useApp();
  const directory = useResource(() => api.clubRoles(), [api]);
  const action = useAction();
  const [editing, setEditing] = useState<ClubRole | 'new'>();
  const [removing, setRemoving] = useState<ClubRole>();
  const [name, setName] = useState('');
  const [features, setFeatures] = useState<ClubFeature[]>([]);
  const [taskLabel, setTaskLabel] = useState<Role>('treasurer');
  function open(role: ClubRole | 'new') {
    setEditing(role);
    setName(role === 'new' ? '' : role.name);
    setFeatures(role === 'new' ? [] : role.features);
    setTaskLabel(role === 'new' ? 'treasurer' : role.task_label);
    action.clearError();
  }
  function changed() {
    directory.reload();
    refresh();
    onChanged();
  }
  return (
    <section className="panel" id="roles">
      <div className="panel-header">
        <h2>Club roles</h2>
        <button className="button small" onClick={() => open('new')} disabled={!directory.value}>
          New role
        </button>
      </div>
      <Resource loading={directory.loading} error={directory.error} retry={directory.reload}>
        {directory.value?.roles.map((role) => (
          <div className="document-row" key={role.key}>
            <div>
              <strong>{role.name}</strong>
              <small>
                {role.holders} member{role.holders === 1 ? '' : 's'}
              </small>
            </div>
            {role.base ? (
              <span className="inline-note">Base role</span>
            ) : (
              role.editable && (
                <div className="compact-actions">
                  <button className="button small" onClick={() => open(role)}>
                    Edit {role.name}
                  </button>
                  <button
                    className="text-button"
                    disabled={role.holders > 0}
                    onClick={() => {
                      action.clearError();
                      setRemoving(role);
                    }}
                  >
                    Delete {role.name}
                  </button>
                </div>
              )
            )}
          </div>
        ))}
      </Resource>
      <Modal
        open={editing !== undefined}
        title={editing === 'new' ? 'New club role' : 'Edit club role'}
        onClose={() => setEditing(undefined)}
      >
        <form
          onSubmit={async (event) => {
            event.preventDefault();
            if (!editing) return;
            const input = { name: name.trim(), features, task_label: taskLabel };
            const result = await action.run(() =>
              editing === 'new'
                ? api.createClubRole(input)
                : api.updateClubRole(editing.key, input),
            );
            if (result.ok) {
              setEditing(undefined);
              changed();
            }
          }}
        >
          <label className="field">
            <span>Role name</span>
            <input
              required
              maxLength={80}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </label>
          <label className="field">
            <span>Task assignment label</span>
            <select
              value={taskLabel}
              onChange={(event) => setTaskLabel(event.target.value as Role)}
            >
              {directory.value?.task_labels.map((role) => (
                <option key={role} value={role}>
                  {roleLabels[role]}
                </option>
              ))}
            </select>
          </label>
          <fieldset className="role-grants">
            <legend>Permissions</legend>
            {directory.value?.features.map((feature) => (
              <label key={feature}>
                <input
                  type="checkbox"
                  checked={features.includes(feature)}
                  onChange={(event) =>
                    setFeatures(
                      event.target.checked
                        ? [...features, feature]
                        : features.filter((value) => value !== feature),
                    )
                  }
                />
                {featureLabels[feature]}
              </label>
            ))}
          </fieldset>
          <p className="inline-note">
            Changes apply to everyone holding this role. Shared calendar access changes are queued
            for Google.
          </p>
          <ErrorNotice message={action.error} />
          <div className="form-actions">
            <button className="button primary" disabled={action.pending || !name.trim()}>
              Save role
            </button>
            <button type="button" className="button" onClick={() => setEditing(undefined)}>
              Cancel
            </button>
          </div>
        </form>
      </Modal>
      <Modal open={!!removing} title="Delete this role?" onClose={() => setRemoving(undefined)}>
        <p>{removing?.name} will be removed. Roles with members must be reassigned first.</p>
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button
            className="button danger"
            disabled={action.pending}
            onClick={async () => {
              if (!removing) return;
              const result = await action.run(() => api.deleteClubRole(removing.key));
              if (result.ok) {
                setRemoving(undefined);
                changed();
              }
            }}
          >
            Delete role
          </button>
          <button className="button" onClick={() => setRemoving(undefined)}>
            Cancel
          </button>
        </div>
      </Modal>
    </section>
  );
}
