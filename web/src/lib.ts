import type { ProposalAnswer } from './api/types';
export function formatDate(value: string, long = false) {
  const date = new Date(value.length === 10 ? `${value}T12:00:00` : value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString('en-GB', {
        day: 'numeric',
        month: long ? 'long' : 'short',
        ...(long ? { year: 'numeric' } : {}),
      });
}

export function todayInBeirut(now = new Date()) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Beirut',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(now);
  const get = (type: string) => parts.find((part) => part.type === type)!.value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}
export function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleTimeString('en-GB', {
        hour: '2-digit',
        minute: '2-digit',
        timeZone: 'Asia/Beirut',
      });
}
export function downloadText(name: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function copyText(content: string) {
  if (!navigator.clipboard)
    throw new Error('Clipboard access is unavailable. Select the text to copy it.');
  await navigator.clipboard.writeText(content);
}

export function proposalLine(a: ProposalAnswer) {
  const empty = a.file ? '[Attach the file on the OSA form]' : '[Needs your input]';
  return `${a.field_id.toUpperCase()} · ${a.label}\n${a.value || empty}`;
}

/** What the person still has to do, counted from the rows (F-632). */
export function proposalSummary(rows: ProposalAnswer[]) {
  // A row with words but a part not given is marked missing by the server and still counts (F-648).
  const missing = rows.filter((a) => (!a.value || a.origin === 'missing') && !a.file).length;
  const check = rows.filter(
    (a) => a.value && (a.origin === 'inferred' || a.origin === 'default'),
  ).length;
  const files = rows.filter((a) => a.file).length;
  const parts = [
    missing && `${missing} to fill`,
    check && `${check} guessed or assumed to check`,
    files && `${files} file${files === 1 ? '' : 's'} to attach if needed`,
  ].filter(Boolean);
  return `${rows.length} questions. ${parts.length ? `You still have: ${parts.join(', ')}.` : 'Every answer is filled; check each source.'}`;
}
