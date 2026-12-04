import type { AgentRun } from '../api/types';
import { isTimeout, isUnconfirmedMutation } from '../api/errors';

/** What the page was waiting for when its own request ended without a reply. */
export interface Follow {
  from: number;
  since: number;
  status: AgentRun['status'];
  action: 'answer' | 'continue';
}

/** A wait that ran out, a lost reply or a 5xx from a proxy: the server may well be planning on (F-723). */
export function serverMayStillBeWorking(error: unknown): boolean {
  return isTimeout(error) || isUnconfirmedMutation(error);
}

/** The run has not moved past where it was when the request was sent, so keep following it. */
export function stillWaiting(
  next: Pick<AgentRun, 'status' | 'steps_used'>,
  follow: Follow,
): boolean {
  return next.status === follow.status && next.steps_used <= follow.from;
}
