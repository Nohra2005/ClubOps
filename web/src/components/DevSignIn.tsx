import { useState } from 'react';
import { createApi } from '../api';
import { ErrorNotice } from './ui';
import { useAction } from '../hooks';
import { signInAndLand } from '../admin/landing';
import { useRoleChoice } from './RoleChoice';

/** Included only when a local build explicitly enables VITE_DEV_LOGIN. Server permissions still apply. */
export function DevSignIn() {
  const [email, setEmail] = useState('president@example.com');
  const action = useAction();
  const role = useRoleChoice();
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        if (action.pending) return;
        await action.run(() =>
          signInAndLand((as) => createApi().signInDev(email, as), { email }, role.choose),
        );
      }}
    >
      <p className="inline-note">Local development only. Use a cabinet test account.</p>
      <label className="field">
        <span>Development email</span>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          maxLength={254}
        />
      </label>
      {role.node}
      <ErrorNotice message={action.error} />
      <button className="button primary" disabled={action.pending}>
        {action.pending ? 'Signing in…' : 'Sign in locally'}
      </button>
    </form>
  );
}
