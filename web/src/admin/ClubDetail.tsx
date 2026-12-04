import { useState } from 'react';
import { Link, useParams } from 'react-router';
import { Archive, ArrowLeft, Pencil, RotateCcw, UserMinus } from 'lucide-react';
import { ErrorNotice, Modal, PageHeading, Resource } from '../components/ui';
import { useAction, useResource } from '../hooks';
import { Reason, useAdmin } from './AdminApp';
import { AdminClubMark } from './Clubs';
import { reasonOk, shortDate, type AdminClubDetail, type AdminPerson } from './model';

export default function AdminClubDetailPage() {
  const { api, notify } = useAdmin();
  const { id = '' } = useParams();
  const club = useResource(() => api.adminClub(id), [api, id]);
  const [dialog, setDialog] = useState<'rename' | 'archive' | 'restore'>();
  const [removing, setRemoving] = useState<AdminPerson>();
  const done = (text: string) => {
    setDialog(undefined);
    setRemoving(undefined);
    notify(text);
    club.reload();
  };
  const value = club.value;
  return (
    <>
      <Link
        className="text-button admin-back"
        to={value?.status === 'archived' ? '/admin/clubs?status=archived' : '/admin/clubs'}
      >
        <ArrowLeft size={15} /> All clubs
      </Link>
      <Resource loading={club.loading} error={club.error} retry={club.reload}>
        {value && (
          <>
            <div className="admin-club-heading">
              <AdminClubMark club={value} />
              <PageHeading
                title={value.name}
                description={
                  value.status === 'archived'
                    ? `Archived ${shortDate(value.archived_at)} · ${value.archive_reason ?? ''}`
                    : `Active since ${shortDate(value.created_at)} · ${value.id}`
                }
                action={
                  <div className="compact-actions">
                    <button className="button small" onClick={() => setDialog('rename')}>
                      <Pencil size={14} /> Rename
                    </button>
                    {value.status === 'active' ? (
                      <button className="button small danger" onClick={() => setDialog('archive')}>
                        <Archive size={14} /> Archive
                      </button>
                    ) : (
                      <button className="button small primary" onClick={() => setDialog('restore')}>
                        <RotateCcw size={14} /> Restore
                      </button>
                    )}
                  </div>
                }
              />
            </div>
            <section className="panel">
              <div className="panel-header">
                <h2>Cabinet</h2>
                <p>
                  The president manages the cabinet. You can remove an account only in an abuse
                  case.
                </p>
              </div>
              {value.cabinet.map((person) => (
                <div key={person.member_id} className="document-row">
                  <div>
                    <strong>{person.name}</strong>
                    <small>
                      {person.role_name ?? person.role_key} · {person.email}
                    </small>
                  </div>
                  {person.role === 'president' ? (
                    <span className="status status-approved">President</span>
                  ) : (
                    <button className="button small" onClick={() => setRemoving(person)}>
                      <UserMinus size={14} /> Remove
                    </button>
                  )}
                </div>
              ))}
            </section>
            <section className="panel">
              <div className="panel-header">
                <h2>Roles</h2>
              </div>
              <ul className="admin-roles">
                {value.roles.map((role) => (
                  <li key={role.key}>
                    {role.name} <small>· {role.holders}</small>
                  </li>
                ))}
              </ul>
            </section>
            {dialog === 'rename' && (
              <RenameDialog club={value} onClose={() => setDialog(undefined)} onDone={done} />
            )}
            {(dialog === 'archive' || dialog === 'restore') && (
              <StatusDialog
                club={value}
                kind={dialog}
                onClose={() => setDialog(undefined)}
                onDone={done}
              />
            )}
            {removing && (
              <RemoveDialog
                club={value}
                person={removing}
                onClose={() => setRemoving(undefined)}
                onDone={done}
              />
            )}
          </>
        )}
      </Resource>
    </>
  );
}

type DialogProps = { club: AdminClubDetail; onClose: () => void; onDone: (text: string) => void };

function RenameDialog({ club, onClose, onDone }: DialogProps) {
  const { api } = useAdmin();
  const [name, setName] = useState(club.name);
  const action = useAction();
  const clean = name.trim();
  return (
    <Modal open title="Rename club" onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const result = await action.run(() => api.renameClub(club.id, clean));
          if (result.ok) onDone(`Renamed to ${result.value.name}.`);
        }}
      >
        <label className="field">
          <span>Club name</span>
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required />
          <small>
            Everyone in the club sees the new name. Its address ({club.id}) stays the same.
          </small>
        </label>
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button
            className="button primary"
            disabled={clean.length < 2 || clean === club.name || action.pending}
          >
            {action.pending ? 'Saving…' : 'Rename'}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function StatusDialog({
  club,
  kind,
  onClose,
  onDone,
}: DialogProps & { kind: 'archive' | 'restore' }) {
  const { api } = useAdmin();
  const [reason, setReason] = useState('');
  const action = useAction();
  const archive = kind === 'archive';
  return (
    <Modal open title={archive ? `Archive ${club.name}` : `Restore ${club.name}`} onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const result = await action.run(() =>
            archive ? api.archiveClub(club.id, reason.trim()) : api.restoreClub(club.id),
          );
          if (result.ok)
            onDone(archive ? `${club.name} is archived.` : `${club.name} is active again.`);
        }}
      >
        {archive ? (
          <>
            <p>
              Its {club.cabinet.length} cabinet accounts are signed out and can't sign in. Its
              forwarded mail, daily read and calendar stop. Nothing is deleted; you can restore it.
            </p>
            <Reason
              label="Reason"
              value={reason}
              onChange={setReason}
              hint="Kept in the activity log and shown on the past club."
            />
          </>
        ) : (
          <p>The cabinet can sign in again, and mail and calendar work start again.</p>
        )}
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button
            className={`button ${archive ? 'danger' : 'primary'}`}
            disabled={(archive && !reasonOk(reason)) || action.pending}
          >
            {action.pending ? 'Saving…' : archive ? 'Archive club' : 'Restore club'}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function RemoveDialog({ club, person, onClose, onDone }: DialogProps & { person: AdminPerson }) {
  const { api } = useAdmin();
  const [reason, setReason] = useState('');
  const action = useAction();
  return (
    <Modal open title={`Remove ${person.name}`} onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const result = await action.run(() =>
            api.removeClubMember(club.id, person.member_id, reason.trim()),
          );
          if (result.ok) onDone(`${person.name} was removed from ${club.name}.`);
        }}
      >
        <p>
          {person.email} is signed out and loses access to {club.name}. Only the president can add
          them back.
        </p>
        <Reason
          label="Reason"
          value={reason}
          onChange={setReason}
          hint="Kept in the activity log."
        />
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button className="button danger" disabled={!reasonOk(reason) || action.pending}>
            {action.pending ? 'Removing…' : 'Remove account'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
