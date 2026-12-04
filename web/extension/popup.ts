import { CLUBOPS_ORIGIN, isOsaForm, type FillResult, type OsaEventList } from '../src/osa/protocol';

const element = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const events = element<HTMLSelectElement>('event');
const fill = element<HTMLButtonElement>('fill');
const refresh = element<HTMLButtonElement>('refresh');
const error = element<HTMLParagraphElement>('error');
const context = element<HTMLParagraphElement>('context');
const result = element<HTMLElement>('result');
element<HTMLAnchorElement>('open-clubops').href = `${__OSA_ORIGINS__[0] || CLUBOPS_ORIGIN}/events`;
let listing: OsaEventList | undefined;
// The ClubOps tab to read from: the one that opened this form, otherwise the first open one.
let appTabId: number | undefined;
let formTabId: number | undefined;
let busy = false;

function showError(message: string) {
  error.textContent = message;
  error.hidden = false;
}
function busyState(value: boolean) {
  busy = value;
  fill.disabled = value || !listing || !events.value || formTabId === undefined;
  refresh.disabled = value;
  events.disabled = value || !listing?.events.length;
  fill.textContent = value
    ? 'Working…'
    : listing?.demo
      ? 'Fill with demo answers'
      : 'Fill OSA form';
}

async function appRequest(request: unknown): Promise<unknown> {
  const tabId = appTabId;
  if (tabId === undefined) throw new Error('Open a signed-in ClubOps tab.');
  const tab = await chrome.tabs.get(tabId);
  if (!tab.url || !__OSA_ORIGINS__.includes(new URL(tab.url).origin))
    throw new Error('This ClubOps tab moved. Choose Refresh events.');
  let reply;
  try {
    reply = await chrome.tabs.sendMessage(tabId, request);
  } catch {
    // No relay in that tab (opened before the extension was installed or reloaded): add it, retry once.
    try {
      await chrome.scripting.executeScript({ target: { tabId }, files: ['app-bridge.js'] });
      reply = await chrome.tabs.sendMessage(tabId, request);
    } catch {
      throw new Error(
        'Could not reach ClubOps. Reload the ClubOps tab, then choose Refresh events.',
      );
    }
  }
  if (!reply?.ok) throw new Error(reply?.error || 'Sign in to ClubOps and refresh its tab.');
  return reply.value;
}

async function loadEvents(preferred?: string) {
  listing = undefined;
  events.replaceChildren();
  result.hidden = true;
  error.hidden = true;
  busyState(true);
  try {
    const value = await appRequest({ type: 'LIST_EVENTS' });
    if (!value || typeof value !== 'object' || !('events' in value) || !Array.isArray(value.events))
      throw new Error('Update the extension and refresh ClubOps.');
    listing = value as OsaEventList;
    for (const event of listing.events)
      events.add(
        new Option(
          `${event.title || 'Untitled event'}${event.start ? ` · ${event.start.slice(0, 10)}` : ''}`,
          event.id,
        ),
      );
    if (preferred) {
      if (listing.events.some((event) => event.id === preferred)) events.value = preferred;
      else {
        events.selectedIndex = -1;
        showError('That event is no longer available. Choose an event explicitly.');
      }
    }
    context.textContent = `${listing.clubName}${listing.demo ? ' · DEMO answers' : ''}${listing.events.length ? '' : ' · No active events with proposals. Open or plan an event in ClubOps.'}`;
  } catch (cause) {
    listing = undefined;
    context.textContent = '';
    showError(cause instanceof Error ? cause.message : 'Open ClubOps and refresh its tab.');
  } finally {
    busyState(false);
  }
}

async function initialize() {
  busyState(true);
  const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
  formTabId = active?.id !== undefined && isOsaForm(active.url || '') ? active.id : undefined;
  if (formTabId === undefined)
    showError('Open the OSA proposal form and click this extension there.');
  const stored =
    formTabId === undefined
      ? undefined
      : (await chrome.storage.session.get(`pending:${formTabId}`))[`pending:${formTabId}`];
  const pending =
    stored &&
    typeof stored === 'object' &&
    'tabId' in stored &&
    'eventId' in stored &&
    typeof stored.tabId === 'number' &&
    typeof stored.eventId === 'string'
      ? { tabId: stored.tabId, eventId: stored.eventId }
      : undefined;
  const tabs = await chrome.tabs.query({ url: __OSA_ORIGINS__.map((origin) => `${origin}/*`) });
  const ids = tabs
    .filter((tab) => tab.url && __OSA_ORIGINS__.includes(new URL(tab.url).origin))
    .flatMap((tab) => (tab.id === undefined ? [] : [tab.id]));
  appTabId = pending && ids.includes(pending.tabId) ? pending.tabId : ids[0];
  if (appTabId !== undefined) {
    await loadEvents(pending?.eventId);
    if (formTabId === undefined)
      showError('Open the OSA proposal form and click this extension there.');
    else
      displayStatus((await chrome.storage.session.get(`fill:${formTabId}`))[`fill:${formTabId}`]);
  } else {
    showError('Open ClubOps and sign in, then choose Refresh events.');
    busyState(false);
  }
}

events.addEventListener('change', () => {
  result.hidden = true;
  busyState(false);
});
refresh.addEventListener('click', () => {
  if (!busy) void initialize().catch(() => showError('Could not connect. Refresh ClubOps.'));
});
function displayStatus(status: unknown) {
  if (!status || typeof status !== 'object') return;
  const state = status as {
    running?: boolean;
    startedAt?: number;
    error?: string;
    result?: FillResult;
  };
  if (state.running) {
    if (state.startedAt && Date.now() - state.startedAt > 120_000) {
      busyState(false);
      showError(
        'The previous fill did not finish reporting. Review the form, then refresh it before retrying.',
      );
    } else {
      busyState(true);
      context.textContent = 'Filling the form? You can reopen this popup to see the report.';
    }
    return;
  }
  busyState(false);
  if (state.error) {
    showError(state.error);
    return;
  }
  const value = state.result;
  if (!value?.rows) return;
  error.hidden = true;
  element('summary').textContent =
    `${value.title} ? saved revision ${value.revision}. ${value.rows.filter((row) => row.state === 'filled').length} filled; ${value.rows.filter((row) => row.state === 'kept').length} kept; ${value.rows.filter((row) => row.state === 'manual').length} to review. Nothing submitted.`;
  const rows = element<HTMLUListElement>('rows');
  rows.replaceChildren();
  for (const row of value.rows) {
    const item = document.createElement('li');
    item.dataset.state = row.state;
    item.textContent = `${row.fieldId.toUpperCase()} ? ${row.label}: ${row.reason}`;
    rows.append(item);
  }
  result.hidden = false;
}
chrome.storage.onChanged.addListener((changes, area) => {
  const key = `fill:${formTabId}`;
  if (area === 'session' && changes[key]) displayStatus(changes[key].newValue);
});
fill.addEventListener('click', () => {
  if (busy || !listing || formTabId === undefined || !events.value) return;
  busyState(true);
  error.hidden = true;
  result.hidden = true;
  void chrome.runtime
    .sendMessage({
      type: 'FILL_FORM',
      formTabId,
      appTabId,
      eventId: events.value,
      scope: listing.scope,
      overwrite: element<HTMLInputElement>('overwrite').checked,
      includeGuesses: element<HTMLInputElement>('guesses').checked,
    })
    .then((reply) => {
      if (!reply?.ok) {
        busyState(false);
        showError(reply?.error || 'Could not start filling. Retry.');
      }
    })
    .catch(() => {
      busyState(false);
      showError('Could not start filling. Reopen the extension and retry.');
    });
});

void initialize().catch(() => {
  busyState(false);
  showError('Could not connect. Open ClubOps and try again.');
});
