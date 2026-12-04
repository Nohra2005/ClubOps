import { useRef, useState } from 'react';
import type { Side } from '../admin/landing';

/** J-40: asks "president or admin?" for an address that is both. Switching sides means signing out and in again. */
export function useRoleChoice() {
  const resolver = useRef<((side: Side) => void) | null>(null);
  const [asking, setAsking] = useState(false);
  const choose = () =>
    new Promise<Side>((resolve) => {
      resolver.current = resolve;
      setAsking(true);
    });
  const pick = (side: Side) => {
    resolver.current?.(side);
    resolver.current = null;
    setAsking(false);
  };
  const node = asking ? (
    <div role="group" aria-label="Choose a side to test">
      <p>Test as president or as admin?</p>
      <button className="button primary" onClick={() => pick('president')}>
        President
      </button>{' '}
      <button className="button" onClick={() => pick('admin')}>
        Admin
      </button>
      <p className="inline-note">To switch later, sign out and sign in again.</p>
    </div>
  ) : null;
  return { choose, node };
}
