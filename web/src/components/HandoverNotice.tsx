import { useApp } from '../AppContext';
import { useAction } from '../hooks';
import { ErrorNotice } from './ui';

/** The notice an outgoing officer (or the president) sees once a successor accepted: "you may leave now". */
export function HandoverNotice() {
  const { api, me } = useApp();
  const action = useAction();
  const accepted = me.handover_accepted ?? [];
  if (api.mode !== 'http' || accepted.length === 0) return null;
  return (
    <section className="handover-notice" role="status" aria-label="Handover accepted">
      {accepted.map((invite) => {
        const own = invite.outgoing_id === me.user.member_id;
        return (
          <div key={invite.invite_id} className="handover-notice-row">
            <span>
              <strong>{invite.name}</strong> accepted to become {invite.role_name}.{' '}
              {own ? 'You may leave now.' : `${invite.outgoing_name} may leave now.`}
            </span>
            <button
              type="button"
              className="button primary"
              disabled={action.pending}
              onClick={async () => {
                const result = await action.run(() => api.leaveInvite(invite.invite_id));
                if (!result.ok) return;
                if (result.value.sessionEnded) window.location.assign('/login');
                else window.location.reload();
              }}
            >
              {action.pending ? 'Leaving…' : own ? 'Leave' : `Hand over to ${invite.name}`}
            </button>
          </div>
        );
      })}
      <ErrorNotice message={action.error} />
    </section>
  );
}
