import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { Check } from 'lucide-react';
import { createApi } from '../api';
import { GoogleSignIn } from '../components/GoogleSignIn';
import { useResource } from '../hooks';
import { ErrorNotice } from '../components/ui';
import type { InvitePreview } from '../handover/invites';

/** Public route, opened from the invitation e-mail. Only the invited Google account can accept; accepting hands the
 *  role over at once and signs the successor in (D-227), so the page then opens the app. */
export default function AcceptInvite() {
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim();
  const api = createApi();
  const preview = useResource(() => api.invitePreview(token), [token]);
  const [accepted, setAccepted] = useState<InvitePreview | null>(null);
  const shown = accepted ?? preview.value;
  const done = shown?.status === 'accepted' || shown?.status === 'done';
  return (
    <main className="login-page">
      <div className="login-art">
        <Link to="/events" className="brand">
          <div className="brand-symbol">
            c<span>•</span>
          </div>
          <span>clubops.</span>
        </Link>
      </div>
      <div className="login-form">
        {!token || preview.error ? (
          <>
            <h1>Invitation</h1>
            <ErrorNotice
              message={!token ? 'This invitation link is incomplete.' : (preview.error ?? '')}
            />
          </>
        ) : !shown ? (
          <p role="status">Loading your invitation…</p>
        ) : done ? (
          <>
            <h1>
              <Check size={22} /> Accepted
            </h1>
            <p>
              You are now {shown.role_name} of {shown.club_name}. Sign in to ClubOps with this
              Google account to continue.
            </p>
            <a className="button primary" href="/">
              Open ClubOps
            </a>
          </>
        ) : shown.status === 'pending' ? (
          <>
            <h1>
              You're invited to become {shown.role_name} of {shown.club_name}
            </h1>
            <p>
              Sign in with the Google account this invitation was sent to, {shown.name}, to accept.
              You take over the role as soon as you sign in.
            </p>
            {clientId ? (
              <GoogleSignIn
                clientId={clientId}
                pendingLabel="Accepting your invitation..."
                onCredential={async (credential) => {
                  const done = await api.acceptInvite(token, credential);
                  setAccepted(done);
                  // The server signed this person in to their new role: open the app with that session.
                  window.location.assign('/');
                }}
                onSuccess={() => undefined}
              />
            ) : (
              <p role="status" className="inline-note">
                Google sign-in needs to be configured by your club administrator.
              </p>
            )}
          </>
        ) : (
          <>
            <h1>Invitation</h1>
            <p>This invitation is {shown.status}. Ask the current officer for a new one.</p>
          </>
        )}
      </div>
    </main>
  );
}
