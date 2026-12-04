import type { AgentRun } from '../api/types';
import { ApiError, isTimeout } from '../api/errors';

/** What the page was waiting for when its own request ended without a reply. */
export interface Follow {
  from: number;
  since: number;
  status: AgentRun['status'];
  action: 'answer' | 'continue';
}

/** The wait itself ran out (the browser's, or a proxy's 504): the server is most likely planning on (F-724).
 *  Other lost replies (0, 5xx) stay "unconfirmed": the page asks the person to check status (F-698). */
export function serverMayStillBeWorking(error: unknown): boolean {
  return isTimeout(error) || (error instanceof ApiError && error.status === 504);
}

/** The run has not moved past where it was when the request was sent, so keep following it. */
export function stillWaiting(
  next: Pick<AgentRun, 'status' | 'steps_used'>,
  follow: Follow,
): boolean {
  return next.status === follow.status && next.steps_used <= follow.from;
}
