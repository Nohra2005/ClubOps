/** Isolated-world relay. No authentication keys or proposal answers are persisted here. */
(() => {
  if (!__OSA_ORIGINS__.includes(location.origin) || window.top !== window) return;
  const channel = 'clubops-osa-v1';
  // Guard per extension instance: after an update or reload, the old relay is dead and a new
  // one must register even though the page was not reloaded.
  const isolated = globalThis as typeof globalThis & { clubopsOsaRelay?: unknown };
  if (isolated.clubopsOsaRelay === chrome.runtime) return;
  isolated.clubopsOsaRelay = chrome.runtime;
  chrome.runtime.onMessage.addListener((request: unknown, sender, respond) => {
    if (
      sender.id !== chrome.runtime.id ||
      !request ||
      typeof request !== 'object' ||
      !('type' in request) ||
      !['LIST_EVENTS', 'PREPARE_EVENT'].includes(String(request.type))
    )
      return;
    const id = crypto.randomUUID();
    const timer = setTimeout(() => {
      window.removeEventListener('message', receive);
      respond({ ok: false, error: 'Open ClubOps, sign in, and refresh its tab before retrying.' });
    }, 12_000);
    const receive = (event: MessageEvent) => {
      if (
        event.source !== window ||
        event.origin !== location.origin ||
        event.data?.channel !== channel ||
        event.data.direction !== 'from-app' ||
        event.data.id !== id
      )
        return;
      clearTimeout(timer);
      window.removeEventListener('message', receive);
      respond(event.data);
    };
    window.addEventListener('message', receive);
    window.postMessage({ channel, direction: 'to-app', id, request }, location.origin);
    return true;
  });
})();
