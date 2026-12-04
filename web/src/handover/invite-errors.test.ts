import { describe, expect, it } from 'vitest';
import { ApiClient, type RequestOptions } from '../api/client';

describe('handover invitation calls', () => {
  it('ask for the server wording so a refusal says why, not "ClubOps couldn\'t finish this"', async () => {
    const seen: Array<RequestOptions | undefined> = [];
    const api = new ApiClient(async (_path, options) => {
      seen.push(options);
      return { invited: true, left: true, session_ended: false };
    }, 'http');
    await api.inviteSuccessor('president', 'hi-1', 'Name', 'a@b.co');
    await api.cancelInvite('inv-1');
    await api.leaveInvite('inv-1');
    await api.acceptInvite('token-token', 'credential');
    expect(seen).toHaveLength(4);
    expect(seen.every((o) => o?.publicErrorDetail === 'plain')).toBe(true);
  });
});
