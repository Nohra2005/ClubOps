import ClubRequest from '../roles/ClubRequest';
import { useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { apiMode } from '../api';
import { GoogleSignIn } from '../components/GoogleSignIn';
import { DevSignIn } from '../components/DevSignIn';

/** Public route: it must remain reachable when /me is unauthorized or the server is down. */
export default function Login() {
  const [requestingClub, setRequestingClub] = useState(false);
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim();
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
        <h1>{apiMode === 'demo' ? 'ClubOps demo' : 'Sign in'}</h1>
        <p>
          {apiMode === 'demo'
            ? 'Explore a sample club workspace without a Google account.'
            : "Use the Google account on your club's cabinet list."}
        </p>
        {apiMode === 'http' ? (
          import.meta.env.VITE_DEV_LOGIN === '1' ? (
            <DevSignIn />
          ) : clientId ? (
            !requestingClub && <GoogleSignIn clientId={clientId} />
          ) : (
            <p role="status" className="inline-note">
              Google sign-in needs to be configured by your club administrator.
            </p>
          )
        ) : (
          <a className="button primary" href="/events">
            Explore the demo <ArrowRight size={16} aria-hidden="true" />
          </a>
        )}
        {apiMode === 'http' && clientId && (
          <ClubRequest clientId={clientId} onOpenChange={setRequestingClub} />
        )}
        <small>
          <Link to="/privacy">Privacy policy</Link>
        </small>
      </div>
    </main>
  );
}
