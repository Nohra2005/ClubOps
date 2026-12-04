import { describe, expect, it } from 'vitest';
import { ApiError } from '../api/errors';
import { serverMayStillBeWorking, stillWaiting, type Follow } from './followRun';

const follow: Follow = { from: 3, since: 0, status: 'limit_reached', action: 'continue' };

describe('following a plan after a request ends without a reply (F-466)', () => {
  it('treats a timed-out wait and a proxy 504 as "still working", not as an error', () => {
    expect(serverMayStillBeWorking(new ApiError('This took too long.', 0, true))).toBe(true);
    expect(serverMayStillBeWorking(new ApiError('Gateway timeout.', 504))).toBe(true);
  });
  it('leaves other lost replies to the "check plan status" step', () => {
    expect(serverMayStillBeWorking(new ApiError("Can't reach ClubOps.", 0))).toBe(false);
    expect(serverMayStillBeWorking(new ApiError('Lost.', 503))).toBe(false);
  });
  it('shows real refusals', () => {
    expect(serverMayStillBeWorking(new ApiError('No permission.', 403))).toBe(false);
    expect(serverMayStillBeWorking(new ApiError('Changed.', 409))).toBe(false);
  });
  it('keeps following until the run moves on', () => {
    expect(stillWaiting({ status: 'limit_reached', steps_used: 3 }, follow)).toBe(true);
    expect(stillWaiting({ status: 'working', steps_used: 3 }, follow)).toBe(false);
    expect(stillWaiting({ status: 'limit_reached', steps_used: 5 }, follow)).toBe(false);
  });
});
