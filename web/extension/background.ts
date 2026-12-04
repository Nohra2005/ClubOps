import { OSA_FORM_URL, isOsaForm, isScope, readSnapshot } from '../src/osa/protocol';
import { fillOsaForm } from './adapter';

const filling = new Set<number>();

// The worker owns a fill so closing the popup cannot lose the operation or its report.
chrome.runtime.onMessage.addListener((request: unknown, sender, respond) => {
  if (sender.id !== chrome.runtime.id || sender.url !== chrome.runtime.getURL('popup.html')) return;
  if (
    !request ||
    typeof request !== 'object' ||
    !('type' in request) ||
    request.type !== 'FILL_FORM'
  )
    return;
  const data = request as Record<string, unknown>;
  if (
    !Number.isSafeInteger(data.formTabId) ||
    !Number.isSafeInteger(data.appTabId) ||
    typeof data.eventId !== 'string' ||
    !data.eventId.trim() ||
    data.eventId.length > 300 ||
    !isScope(data.scope) ||
    typeof data.overwrite !== 'boolean' ||
    typeof data.includeGuesses !== 'boolean'
  ) {
    respond({ ok: false, error: 'Choose an event first.' });
    return;
  }
  const formTabId = data.formTabId as number;
  const scope = data.scope;
  if (filling.has(formTabId)) {
    respond({ ok: false, error: 'This form is already being filled.' });
    return;
  }
  filling.add(formTabId);
  let acknowledged = false;
  void (async () => {
    const key = `fill:${formTabId}`;
    try {
      await chrome.storage.session.set({ [key]: { running: true, startedAt: Date.now() } });
      respond({ ok: true });
      acknowledged = true;
      const app = await chrome.tabs.get(data.appTabId as number);
      if (!app.url || !__OSA_ORIGINS__.includes(new URL(app.url).origin))
        throw new Error('The ClubOps tab moved. Refresh events.');
      const ask = () =>
        chrome.tabs.sendMessage(
          data.appTabId as number,
          { type: 'PREPARE_EVENT', eventId: data.eventId, scope: data.scope },
          { frameId: 0 },
        );
      const reply = await ask().catch(async () => {
        // The relay is missing after an extension reload: add it to the ClubOps tab and retry once.
        await chrome.scripting.executeScript({
          target: { tabId: data.appTabId as number },
          files: ['app-bridge.js'],
        });
        return ask();
      });
      if (!reply?.ok) throw new Error(reply?.error || 'Sign in to ClubOps and refresh its tab.');
      const snapshot = readSnapshot(reply.value);
      if (
        snapshot.eventId !== data.eventId ||
        snapshot.scope.clubId !== scope.clubId ||
        snapshot.scope.memberId !== scope.memberId
      )
        throw new Error('Your ClubOps club or account changed. Choose the event again.');
      const target = await chrome.tabs.get(formTabId);
      if (!isOsaForm(target.url || ''))
        throw new Error('The form tab moved. Open the OSA form and retry.');
      const response = await chrome.scripting.executeScript({
        target: { tabId: formTabId },
        func: fillOsaForm,
        args: [
          snapshot,
          { overwrite: data.overwrite as boolean, includeGuesses: data.includeGuesses as boolean },
        ],
      });
      const result = response[0]?.result;
      if (!result?.rows) throw new Error('The form is not ready. Finish AUB sign-in and retry.');
      await chrome.storage.session.set({ [key]: { running: false, result } });
    } catch (error) {
      await chrome.storage.session.set({
        [key]: {
          running: false,
          error:
            error instanceof Error
              ? error.message
              : 'Could not fill. Review the form before retrying.',
        },
      });
      if (!acknowledged)
        respond({ ok: false, error: 'Could not start filling. Review the form and retry.' });
    } finally {
      filling.delete(formTabId);
    }
  })();
  return true;
});

function allowedSender(sender: chrome.runtime.MessageSender): boolean {
  try {
    return (
      sender.frameId === 0 &&
      !!sender.tab?.id &&
      !!sender.url &&
      __OSA_ORIGINS__.includes(new URL(sender.url).origin) &&
      sender.origin === new URL(sender.url).origin
    );
  } catch {
    return false;
  }
}

chrome.runtime.onMessageExternal.addListener((request: unknown, sender, respond) => {
  if (!allowedSender(sender) || !request || typeof request !== 'object' || !('type' in request)) {
    respond({ ok: false, error: 'Open the trusted ClubOps site to use this extension.' });
    return;
  }
  if (request.type === 'PING') {
    respond({ ok: true });
    return;
  }
  if (
    request.type !== 'OPEN_FORM' ||
    !('eventId' in request) ||
    typeof request.eventId !== 'string' ||
    !request.eventId.trim() ||
    request.eventId.length > 300
  ) {
    respond({ ok: false, error: 'Choose an event in ClubOps first.' });
    return;
  }
  // Scope this hint to the new form tab. It is never a reusable copy of proposal answers.
  void (async () => {
    try {
      const form = await chrome.tabs.create({ url: OSA_FORM_URL });
      if (form.id !== undefined)
        await chrome.storage.session.set({
          [`pending:${form.id}`]: { tabId: sender.tab!.id, eventId: request.eventId },
        });
      respond({ ok: true });
    } catch {
      respond({ ok: false, error: 'Could not open the OSA form. Try again.' });
    }
  })();
  return true;
});

chrome.tabs.onRemoved.addListener((tabId) => {
  void chrome.storage.session.remove([`pending:${tabId}`, `fill:${tabId}`]);
});

// Installation must also work when ClubOps was already open before Add to Chrome.
chrome.runtime.onInstalled.addListener(() => {
  void (async () => {
    const tabs = await chrome.tabs.query({ url: __OSA_ORIGINS__.map((origin) => `${origin}/*`) });
    for (const tab of tabs) {
      if (tab.id === undefined) continue;
      try {
        await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ['app-bridge.js'],
        });
      } catch {
        // A navigating/closed tab will receive the declared content script on next load.
      }
    }
  })();
});
