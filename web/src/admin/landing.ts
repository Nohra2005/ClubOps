import { createApi } from '../api';
import { ApiError } from '../api/client';
import { isAdminMe } from './model';

/** What a person whose sign-in was refused reads about their own club request (J-38). */
export function requestStatusText(found: {
  status: 'pending' | 'approved' | 'rejected';
  club_name: string;
  reason: string | null;
}): string {
  if (found.status === 'pending')
    return `Your request for ${found.club_name} is waiting for the ClubOps admin. You will get an e-mail once it is decided.`;
  if (found.status === 'rejected')
    return `Your request for ${found.club_name} was not approved. Reason: ${found.reason ?? 'not given'}. You can send a new request below.`;
  return `Your request for ${found.club_name} was approved, but this account can't open it yet. Ask the ClubOps admin to check the Google test-user list.`;
}

/** Sign in, then open the admin dashboard for the admin and the club workspace for everyone else. A refused
 * sign-in looks up the person's own club request, so a requester sees Pending or the rejection reason. */
export type Side = 'president' | 'admin';

export function isChoose(value: unknown): boolean {
  return (
    typeof value === 'object' && value !== null && (value as { kind?: unknown }).kind === 'choose'
  );
}

export async function signInAndLand(
  signIn: (as?: Side) => Promise<unknown>,
  proof: { credential: string } | { email: string },
  choose?: () => Promise<Side>,
): Promise<void> {
  let value: unknown;
  try {
    value = await signIn();
    // J-40: an address that is both admin and cabinet is asked which side to test, then signs in as that side
    if (isChoose(value) && choose) value = await signIn(await choose());
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 403) {
      const found = await createApi().myClubRequest(proof);
      if (found) throw new Error(requestStatusText(found), { cause });
    }
    throw cause;
  }
  window.location.assign(isAdminMe(value) ? '/admin' : '/events');
}
