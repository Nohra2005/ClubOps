import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiClient, httpTransport } from './client';

afterEach(() => vi.unstubAllGlobals());
describe('real API boundary', () => {
  it('reports a draft service status without exposing upstream diagnostics', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('private provider details', { status: 503 })),
    );
    await expect(
      new ApiClient(httpTransport(), 'http').draft('ev-example', 'announcement'),
    ).rejects.toMatchObject({
      status: 503,
      message: expect.stringContaining('HTTP 503'),
    });
    await expect(
      new ApiClient(httpTransport(), 'http').draft('ev-example', 'announcement'),
    ).rejects.not.toThrow('private provider details');
  });
  it('shows the server’s plain-words reason when a draft cannot be written (F-608)', async () => {
    const reason = "The AI's answer was not a usable draft. Nothing was saved. Try again.";
    for (const status of [409, 422, 502, 503]) {
      vi.stubGlobal(
        'fetch',
        vi.fn().mockResolvedValue(
          new Response(JSON.stringify({ detail: reason }), {
            status,
            headers: { 'content-type': 'application/json' },
          }),
        ),
      );
      await expect(
        new ApiClient(httpTransport(), 'http').draft('ev-example', 'instagram'),
      ).rejects.toMatchObject({ status, message: reason });
    }
  });
  it("shows the server's own words when adding a cabinet member is refused (F-729)", async () => {
    const transport = vi.fn().mockResolvedValue({ member_id: 'm-example' });
    await new ApiClient(transport, 'http').addMember({
      name: 'Synthetic',
      email: 'a@example.com',
      role_key: 'vp',
    });
    expect(transport).toHaveBeenCalledWith('/cabinet', {
      method: 'POST',
      body: { name: 'Synthetic', email: 'a@example.com', role_key: 'vp' },
      publicErrorDetail: 'plain',
    });
  });
  it('approves only the plan it was shown: the revision and its plan_sha256 (D-234, F-470)', async () => {
    const transport = vi.fn().mockResolvedValue({ event_id: 'ev-example' });
    const hash = 'a'.repeat(64);
    await new ApiClient(transport, 'http').approvePlan('ev-example', 3, hash, 2);
    expect(transport).toHaveBeenCalledWith(
      '/events/ev-example/approve-plan',
      expect.objectContaining({
        method: 'POST',
        body: { revision: 3, plan_sha256: hash, repeat_weeks: 2 },
      }),
    );
  });
  it('lists mail deadlines waiting in Review and sends one decision for one (D-236)', async () => {
    const transport = vi.fn().mockResolvedValue([]);
    const client = new ApiClient(transport, 'http');
    await client.mailDeadlines();
    expect(transport).toHaveBeenCalledWith('/review/deadlines', undefined);
    transport.mockResolvedValue({ id: 'dl-0123abcd-treasurer', status: 'approved' });
    await client.decideMailDeadline('dl-0123abcd-treasurer', 'approve');
    expect(transport).toHaveBeenLastCalledWith(
      '/review/deadlines/dl-0123abcd-treasurer',
      expect.objectContaining({ method: 'POST', body: { decision: 'approve' } }),
    );
  });
  it('saves a typed proposal answer on the server (F-608)', async () => {
    const transport = vi.fn().mockResolvedValue({ field_id: 'q18', value: 'Synthetic' });
    await new ApiClient(transport, 'http').saveProposal('ev-example', 'q18', 'Synthetic');
    expect(transport).toHaveBeenCalledWith('/events/ev-example/proposal/q18', {
      method: 'PUT',
      body: { value: 'Synthetic' },
      publicErrorDetail: 'plain',
    });
  });
  it('accepts PDF originals and XLSX while rejecting files over the storage limit', async () => {
    const transport = vi.fn().mockResolvedValue({ item_id: 'kh-synthetic-document' });
    const api = new ApiClient(transport, 'http');
    await expect(
      api.upload(new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'large.txt')),
    ).rejects.toMatchObject({ status: 413 });
    expect(transport).not.toHaveBeenCalled();
    await api.upload(new File(['synthetic spreadsheet'], 'expense.XLSX'));
    expect(transport).toHaveBeenCalledTimes(1);
    expect(transport.mock.calls[0][0]).toBe('/documents');
    expect(transport.mock.calls[0][1].body.get('file').name).toBe('expense.XLSX');
    await api.upload(new File(['%PDF'], 'example.pdf'));
    expect(transport.mock.calls[1][1].body.get('file').name).toBe('example.pdf');
  });
  it('exchanges a Google credential and logs out using the protected cookie-session endpoints', async () => {
    const fetcher = vi.fn().mockImplementation(async () => new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetcher);
    const api = new ApiClient(httpTransport(), 'http');
    await expect(api.signInGoogle('')).rejects.toMatchObject({ status: 422 });
    expect(fetcher).not.toHaveBeenCalled();
    await api.signInGoogle('synthetic-token');
    await api.logout();
    expect(fetcher.mock.calls[0][0]).toBe('/api/auth/google');
    expect(fetcher.mock.calls[0][1].body).toBe('{"credential":"synthetic-token"}');
    expect(fetcher.mock.calls[1][0]).toBe('/api/auth/logout');
    for (const [, request] of fetcher.mock.calls) {
      expect(request.credentials).toBe('include');
      expect(new Headers(request.headers).get('X-Requested-With')).toBe('ClubOps');
    }
  });
  it('an ended session asks the app to sign in again, but a failed sign-in does not (F-698)', async () => {
    const ended = vi.fn();
    vi.stubGlobal('window', new EventTarget());
    window.addEventListener('clubops-signed-out', ended);
    try {
      vi.stubGlobal(
        'fetch',
        vi.fn().mockImplementation(() => Promise.resolve(new Response('', { status: 401 }))),
      );
      const api = new ApiClient(httpTransport(), 'http');
      await expect(api.me()).rejects.toMatchObject({ status: 401 });
      expect(ended).toHaveBeenCalledTimes(1);
      await expect(api.signInGoogle('bad-credential')).rejects.toMatchObject({ status: 401 });
      expect(ended).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener('clubops-signed-out', ended);
    }
  });
  it('explains unimplemented server features without claiming a successful save', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('Not implemented', { status: 501 })),
    );
    await expect(
      new ApiClient(httpTransport(), 'http').teach('A synthetic proposed fact'),
    ).rejects.toMatchObject({
      status: 501,
      message: expect.stringContaining('not connected to the server yet'),
    });
  });
  it('continues the existing backend run through its published endpoint', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          run_id: 'run-example',
          club_id: 'running-club',
          event_id: null,
          status: 'running',
          steps: [],
          steps_used: 0,
          step_limit: 8,
          cost_usd: '0',
          cost_limit_usd: '0.05',
        }),
        { headers: { 'Content-Type': 'application/json' } },
      ),
    );
    vi.stubGlobal('fetch', fetcher);
    const api = new ApiClient(httpTransport(), 'http');
    await expect(api.continueRun('run-example')).resolves.toEqual({ run_id: 'run-example' });
    expect(fetcher.mock.calls[0][0]).toBe('/api/runs/run-example/continue');
    expect(fetcher.mock.calls[0][1].method).toBe('POST');
    await expect(api.stopRun('run-example')).rejects.toMatchObject({ status: 501 });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it('sends CSRF headers on bodiless changes and uploads while the browser sets multipart boundaries', async () => {
    const fetcher = vi.fn().mockImplementation(async () => new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetcher);
    const transport = httpTransport();
    await transport('/events/ev-example/rebuild', { method: 'POST' });
    const upload = new FormData();
    upload.append('file', new File(['Synthetic document'], 'example.txt'));
    await transport('/documents', { method: 'POST', body: upload });
    await transport('/cabinet', { method: 'DELETE', body: { member_id: 'm-example' } });
    await transport('/events');
    for (const [, request] of fetcher.mock.calls.slice(0, 3)) {
      expect(new Headers(request.headers).get('X-Requested-With')).toBe('ClubOps');
      expect(request.credentials).toBe('include');
    }
    expect(new Headers(fetcher.mock.calls[0][1].headers).has('Content-Type')).toBe(false);
    expect(new Headers(fetcher.mock.calls[1][1].headers).has('Content-Type')).toBe(false);
    expect(fetcher.mock.calls[1][1].body).toBe(upload);
    expect(new Headers(fetcher.mock.calls[2][1].headers).get('Content-Type')).toBe(
      'application/json',
    );
    expect(new Headers(fetcher.mock.calls[3][1].headers).has('X-Requested-With')).toBe(false);
  });
  it('uses credentials and encodes identifiers without simulating production writes', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ task_id: 'ev-example/task' }), {
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    vi.stubGlobal('fetch', fetcher);
    const api = new ApiClient(httpTransport('/api'), 'http');
    await api.task('ev-example/task', { state: 'done' });
    expect(fetcher.mock.calls[0][0]).toBe('/api/tasks/ev-example%2Ftask');
    expect(fetcher.mock.calls[0][1]).toMatchObject({
      credentials: 'include',
      method: 'PATCH',
      body: '{"state":"done"}',
    });
    await expect(api.google(true)).rejects.toMatchObject({ status: 501 });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it('rejects HTML instead of treating a login page as saved application data', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          new Response('<html>Sign in</html>', { headers: { 'Content-Type': 'text/html' } }),
        ),
    );
    await expect(new ApiClient(httpTransport(), 'http').events()).rejects.toMatchObject({
      status: 502,
    });
  });
  it('keeps server errors generic and reports loss of connection', async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response('secret upstream details', { status: 500 }))
      .mockRejectedValueOnce(new TypeError('socket failed'));
    vi.stubGlobal('fetch', fetcher);
    const api = new ApiClient(httpTransport(), 'http');
    await expect(api.events()).rejects.toThrow('Your edits are still on this page');
    await expect(api.events()).rejects.toThrow("Can't reach ClubOps");
  });
  it('marks a request whose own wait ran out as timed out, and a lost connection as not', async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener('abort', () =>
              reject(new DOMException('x', 'AbortError')),
            );
          }),
      ),
    );
    const slow = new ApiClient(httpTransport(), 'http').events();
    const caught = slow.catch((error: unknown) => error);
    await vi.advanceTimersByTimeAsync(66_000);
    expect(await caught).toMatchObject({ timedOut: true });
    vi.useRealTimers();
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('socket failed')));
    await expect(new ApiClient(httpTransport(), 'http').events()).rejects.toMatchObject({
      timedOut: false,
    });
  });
});
