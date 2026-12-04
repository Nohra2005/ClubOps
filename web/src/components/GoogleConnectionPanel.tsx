import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router';
import { useApp } from '../AppContext';
import { useAction, useResource } from '../hooks';
import type { GoogleService } from '../api/google-connections';
import { ErrorNotice, Modal, Resource } from './ui';

const states = {
  not_set_up: 'Not configured on the server',
  not_connected: 'Not connected',
  connected: 'Connected',
  reconnect: 'Reconnect needed',
};
export default function GoogleConnectionPanel(props: {
  service: GoogleService;
  onFetched?: () => void;
}) {
  const { api, hasFeature, isPresident } = useApp();
  const allowed =
    props.service === 'calendar'
      ? isPresident || hasFeature('calendar_access')
      : hasFeature('inbox');
  return api.mode === 'http' && allowed ? <Connection {...props} /> : null;
}
function Connection({ service, onFetched }: { service: GoogleService; onFetched?: () => void }) {
  const { api, isPresident } = useApp();
  const connection = useResource(() => api.googleConnection(service), [api, service]);
  const action = useAction();
  const [search] = useSearchParams();
  const [disconnecting, setDisconnecting] = useState(false);
  const [receipt, setReceipt] = useState('');
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const status = connection.value;
  const manage = service === 'calendar' ? isPresident : status?.can_manage === true;
  const name = service === 'calendar' ? 'Google Calendar' : 'Gmail inbox';
  const callback = search.get(service === 'calendar' ? 'google' : 'gmail');
  async function connect() {
    setReceipt('');
    const result = await action.run(() => api.connectGoogle(service));
    if (result.ok && alive.current) window.location.assign(result.value);
  }
  async function disconnect() {
    setReceipt('');
    const result = await action.run(() => api.disconnectGoogle(service));
    if (!alive.current) return;
    if (result.ok) {
      setDisconnecting(false);
      setReceipt('Disconnect request completed.');
    }
    connection.reload();
  }
  async function fetchMail() {
    setReceipt('');
    const result = await action.run(() => api.fetchInbox());
    if (!alive.current) return;
    connection.reload();
    if (result.ok) {
      setReceipt(
        `Fetched: ${result.value.queued} queued, ${result.value.skipped} skipped, ${result.value.not_for_a_club} without a club.`,
      );
      onFetched?.();
    }
  }
  return (
    <section className="panel" aria-label={`${name} connection`}>
      <div className="panel-header">
        <h2>{name}</h2>
        <button
          className="text-button"
          disabled={action.pending || connection.loading}
          onClick={connection.reload}
        >
          Refresh status
        </button>
      </div>
      {callback === 'denied' && (
        <p role="status">Google connection cancelled. You can try again.</p>
      )}
      {callback === 'failed' && (
        <p role="alert">Google connection failed. Check the connection status and try again.</p>
      )}
      {callback === 'connected' && (
        <p role="status">
          {status?.state === 'connected'
            ? `${name} connected.`
            : 'Google returned. The connection has not been confirmed yet.'}
        </p>
      )}
      <Resource loading={connection.loading} error={connection.error} retry={connection.reload}>
        {status && (
          <>
            <p>
              <strong>{states[status.state]}</strong>
              {status.source === 'host' ? ' \u2014 configured on the host' : ''}
            </p>
            {service === 'calendar' && Number(status.access_changes_waiting) > 0 && (
              <p>
                {status.access_changes_waiting} cabinet access{' '}
                {status.access_changes_waiting === 1 ? 'change' : 'changes'} waiting.
              </p>
            )}
            {status.renew_by && (
              <p className="inline-note">
                Google ends this connection 7 days after it was made. Reconnect by {status.renew_by}{' '}
                so mail keeps arriving.
              </p>
            )}
            {service === 'gmail' && status.state === 'connected' && status.can_send === false && (
              <p className="inline-note">
                Sending e-mail is not allowed yet.{' '}
                {manage
                  ? 'Reconnect the Gmail inbox and allow "Send email on your behalf".'
                  : 'The ClubOps admin needs to reconnect the inbox in Admin, Platform and allow sending.'}
              </p>
            )}
            {status.state === 'not_set_up' && (
              <p className="inline-note">Ask the host administrator to configure {name}.</p>
            )}
            {!manage && (
              <p className="inline-note">
                {service === 'calendar'
                  ? 'A president manages this connection.'
                  : 'The ClubOps admin manages this connection.'}
              </p>
            )}
            <div className="form-actions">
              {manage &&
                status.can_connect &&
                status.state !== 'not_set_up' &&
                (status.state !== 'connected' || status.renew_by) && (
                  <button className="button" disabled={action.pending} onClick={connect}>
                    {status.state === 'not_connected' ? 'Connect' : 'Reconnect'} {name}
                  </button>
                )}
              {manage && ['connected', 'reconnect'].includes(status.state) && (
                <button
                  className="button"
                  disabled={action.pending}
                  onClick={() => setDisconnecting(true)}
                >
                  Disconnect {name}
                </button>
              )}
              {service === 'gmail' && (
                <button
                  className="button primary"
                  disabled={action.pending || status.state !== 'connected'}
                  onClick={fetchMail}
                >
                  {action.pending ? 'Working\u2026' : 'Fetch email'}
                </button>
              )}
            </div>
            {service === 'gmail' && (
              <p className="inline-note">
                Fetching saves checked attachments in Documents. AI reading needs a separate
                confirmation.
              </p>
            )}
          </>
        )}
      </Resource>
      {receipt && <p role="status">{receipt}</p>}
      {!disconnecting && <ErrorNotice message={action.error} />}
      <Modal
        open={disconnecting}
        title={`Disconnect ${name}?`}
        onClose={() => {
          if (!action.pending) setDisconnecting(false);
        }}
      >
        <p>
          {service === 'calendar'
            ? 'Queued items stay queued. ClubOps will request cancellation of Google access.'
            : 'This disconnects the shared inbox used by the clubs. It does not delete email.'}
        </p>
        <ErrorNotice message={action.error} />
        <div className="form-actions">
          <button className="button" disabled={action.pending} onClick={disconnect}>
            Confirm disconnect
          </button>
          <button
            className="button"
            disabled={action.pending}
            onClick={() => setDisconnecting(false)}
          >
            Cancel
          </button>
        </div>
      </Modal>
    </section>
  );
}
