import { useState } from 'react';
import { useSearchParams } from 'react-router';
import { ErrorNotice, Modal, PageHeading, Resource } from '../components/ui';
import { useAction, useResource } from '../hooks';
import { useAdmin } from './AdminApp';

const STATES = {
  not_set_up: 'Not configured on the server',
  not_connected: 'Not connected',
  connected: 'Connected',
  reconnect: 'Reconnect needed',
};
const CALLBACK = {
  connected: 'The Gmail inbox is connected.',
  denied: 'Google access was not given. Nothing changed.',
  failed: 'Connecting did not finish. Use the ClubOps inbox account and try again.',
};

/** The host-wide ClubOps Gmail inbox: it reads OSA mail for every club and sends decision e-mails (D-215). */
export default function AdminPlatform() {
  const { api, notify } = useAdmin();
  const gmail = useResource(() => api.adminGmail(), [api]);
  const action = useAction();
  const [search] = useSearchParams();
  const [disconnecting, setDisconnecting] = useState(false);
  const callback = search.get('gmail') as keyof typeof CALLBACK | null;
  const value = gmail.value;
  return (
    <>
      <PageHeading
        title="Platform"
        description="The ClubOps Gmail inbox reads forwarded OSA mail for every club and sends your decisions on club requests."
      />
      {callback && CALLBACK[callback] && (
        <p role="status" className={`notice ${callback === 'connected' ? 'success' : 'warning'}`}>
          {CALLBACK[callback]}
        </p>
      )}
      <Resource loading={gmail.loading} error={gmail.error} retry={gmail.reload}>
        {value && (
          <section className="panel">
            <div className="panel-header">
              <h2>Gmail inbox</h2>
              <span
                className={`status status-${value.state === 'connected' ? 'approved' : 'overdue'}`}
              >
                {STATES[value.state]}
              </span>
            </div>
            <ul className="admin-facts">
              <li>
                Reading OSA mail: <strong>{value.state === 'connected' ? 'on' : 'off'}</strong>
              </li>
              <li>
                Sending decision e-mails:{' '}
                <strong>{value.can_send ? 'allowed' : 'not allowed'}</strong>
                {value.state === 'connected' && !value.can_send && (
                  <small> · Reconnect and tick "Send email on your behalf".</small>
                )}
              </li>
              {value.renew_by && (
                <li>
                  Google ends the key in Testing mode. Reconnect by{' '}
                  <strong>{value.renew_by}</strong>.
                </li>
              )}
            </ul>
            <ErrorNotice message={action.error} />
            {value.can_connect ? (
              <div className="form-actions">
                {value.state === 'connected' && (
                  <button className="button" onClick={() => setDisconnecting(true)}>
                    Disconnect
                  </button>
                )}
                <button
                  className="button primary"
                  disabled={action.pending}
                  onClick={async () => {
                    const result = await action.run(() => api.connectGoogle('gmail'));
                    if (result.ok) window.location.assign(result.value);
                  }}
                >
                  {value.state === 'not_connected'
                    ? 'Connect Gmail inbox'
                    : 'Reconnect Gmail inbox'}
                </button>
              </div>
            ) : (
              <p className="inline-note">
                The server has no Gmail app settings yet (CLUBOPS_GMAIL_CLIENT_ID and redirect
                address).
              </p>
            )}
          </section>
        )}
      </Resource>
      <Modal
        open={disconnecting}
        title="Disconnect the Gmail inbox?"
        onClose={() => setDisconnecting(false)}
      >
        <p>
          Every club stops receiving forwarded OSA mail, and decision e-mails can't be sent until
          you connect again.
        </p>
        <div className="form-actions">
          <button className="button" onClick={() => setDisconnecting(false)}>
            Cancel
          </button>
          <button
            className="button danger"
            disabled={action.pending}
            onClick={async () => {
              const result = await action.run(() => api.disconnectGoogle('gmail'));
              setDisconnecting(false);
              if (result.ok) notify('The Gmail inbox is disconnected.');
              gmail.reload();
            }}
          >
            Disconnect
          </button>
        </div>
      </Modal>
    </>
  );
}
