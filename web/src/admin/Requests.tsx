import SectionTabs from '../components/SectionTabs';
import { useState } from 'react';
import { Check, Mail, RotateCw, X } from 'lucide-react';
import { EmptyState, ErrorNotice, Modal, PageHeading, Resource } from '../components/ui';
import { useAction, useResource } from '../hooks';
import { Reason, useAdmin } from './AdminApp';
import { reasonOk, shortDate, type ClubRequestRow } from './model';

const GOOGLE_TEST_USERS = 'https://console.cloud.google.com/apis/credentials/consent';

export default function AdminRequests() {
  const { api, notify } = useAdmin();
  const [tab, setTab] = useState<'pending' | 'decided'>('pending');
  const rows = useResource(() => api.adminRequests(tab), [api, tab]);
  const [approving, setApproving] = useState<ClubRequestRow>();
  const [rejecting, setRejecting] = useState<ClubRequestRow>();
  const resend = useAction();

  function decided(row: ClubRequestRow) {
    setApproving(undefined);
    setRejecting(undefined);
    notify(
      row.email_status === 'sent'
        ? `${row.club_name}: ${row.status}. ${row.email} was e-mailed.`
        : `${row.club_name}: ${row.status}. The e-mail was not sent${row.email_problem ? `: ${row.email_problem}` : '.'} Use Resend.`,
    );
    rows.reload();
  }

  return (
    <>
      <PageHeading
        title="Club requests"
        description="People who asked to start a club. Approving makes them its president."
      />
      <SectionTabs
        label="Requests"
        value={tab}
        onChange={setTab}
        options={[
          { value: 'pending', label: 'Waiting' },
          { value: 'decided', label: 'Decided' },
        ]}
      />
      <ErrorNotice message={resend.error} />
      <Resource loading={rows.loading} error={rows.error} retry={rows.reload}>
        {rows.value?.length ? (
          <section className="panel">
            {rows.value.map((row) => (
              <article key={row.id} className="document-row admin-request">
                <div>
                  <strong>{row.club_name}</strong>
                  <small>
                    {row.name} · {row.email} · asked {shortDate(row.created_at)}
                  </small>
                  {row.status !== 'pending' && (
                    <small>
                      <span
                        className={`status status-${row.status === 'approved' ? 'approved' : 'cancelled'}`}
                      >
                        {row.status === 'approved' ? 'Approved' : 'Rejected'}
                      </span>{' '}
                      {row.reason && `Reason: ${row.reason} · `}
                      {row.email_status === 'sent' ? (
                        'E-mail sent'
                      ) : (
                        <span className="admin-warning">E-mail not sent</span>
                      )}
                    </small>
                  )}
                </div>
                <div className="compact-actions">
                  {row.status === 'pending' ? (
                    <>
                      <button className="button small" onClick={() => setRejecting(row)}>
                        <X size={14} /> Reject
                      </button>
                      <button className="button small primary" onClick={() => setApproving(row)}>
                        <Check size={14} /> Approve
                      </button>
                    </>
                  ) : (
                    row.email_status !== 'sent' && (
                      <button
                        className="button small"
                        disabled={resend.pending}
                        onClick={async () => {
                          const result = await resend.run(() => api.resendDecision(row.id));
                          if (result.ok) decided(result.value);
                        }}
                      >
                        <RotateCw size={14} /> Resend e-mail
                      </button>
                    )
                  )}
                </div>
              </article>
            ))}
          </section>
        ) : (
          <EmptyState
            title={tab === 'pending' ? 'No requests waiting' : 'No decisions yet'}
            description={
              tab === 'pending'
                ? 'New club requests from the Login page appear here.'
                : 'Approved and rejected requests appear here.'
            }
          />
        )}
      </Resource>
      {approving && (
        <ApproveDialog row={approving} onClose={() => setApproving(undefined)} onDone={decided} />
      )}
      {rejecting && (
        <RejectDialog row={rejecting} onClose={() => setRejecting(undefined)} onDone={decided} />
      )}
    </>
  );
}

function ApproveDialog({
  row,
  onClose,
  onDone,
}: {
  row: ClubRequestRow;
  onClose: () => void;
  onDone: (row: ClubRequestRow) => void;
}) {
  const { api } = useAdmin();
  const [confirmed, setConfirmed] = useState(false);
  const action = useAction();
  return (
    <Modal open title={`Approve ${row.club_name}`} onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const result = await action.run(() => api.approveClubRequest(row.id));
          if (result.ok) onDone(result.value);
        }}
      >
        <p>
          {row.name} ({row.email}) becomes the president of a new club, {row.club_name}. They get an
          e-mail with the sign-in link.
        </p>
        <p className="inline-note">
          Google lets only listed test users sign in to ClubOps. Add {row.email} under{' '}
          <a href={GOOGLE_TEST_USERS} target="_blank" rel="noreferrer">
            Test users in Google Cloud
          </a>{' '}
          first.
        </p>
        <label className="admin-check">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          <span>I added {row.email} as a Google test user</span>
        </label>
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button className="button primary" disabled={!confirmed || action.pending}>
            <Mail size={15} /> {action.pending ? 'Approving…' : 'Approve and e-mail'}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function RejectDialog({
  row,
  onClose,
  onDone,
}: {
  row: ClubRequestRow;
  onClose: () => void;
  onDone: (row: ClubRequestRow) => void;
}) {
  const { api } = useAdmin();
  const [reason, setReason] = useState('');
  const action = useAction();
  return (
    <Modal open title={`Reject ${row.club_name}`} onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const result = await action.run(() => api.rejectClubRequest(row.id, reason.trim()));
          if (result.ok) onDone(result.value);
        }}
      >
        <Reason
          label="Reason"
          value={reason}
          onChange={setReason}
          hint={`${row.email} reads this in the e-mail and on the Login page.`}
        />
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button className="button danger" disabled={!reasonOk(reason) || action.pending}>
            {action.pending ? 'Rejecting…' : 'Reject and e-mail'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
