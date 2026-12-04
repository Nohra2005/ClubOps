import { formatDate, todayInBeirut } from '../lib';

const DAY = 86_400_000;
const months =
  'january february march april may june july august september october november december'.split(
    ' ',
  );
const monthWords = months.map((month) => `${month}|${month.slice(0, 3)}`).join('|') + '|sept';
const writtenDay = String.raw`\d{1,2}(?:st|nd|rd|th)?`;
const dates = new RegExp(
  String.raw`\b(?:\d{4}-\d{2}-\d{2}|(?:${monthWords})\.?\s+${writtenDay}(?:[ ,]+\d{4})?|${writtenDay}\s+(?:${monthWords})(?:[ ,]+\d{4})?|today|yesterday)\b`,
  'gi',
);
const dateQuestion =
  /\b(?:event date|start date|(?:what|which)(?: is the)? (?:date|day)|another date|new date|when (?:is|will|should|does|would))\b/i;
const background =
  /\b(?:last year|previous|was|were|deadline|due|booked|submitted|reference|historical)\b/i;

const dayNumber = (date: string) => Date.parse(`${date}T00:00:00Z`) / DAY;
const pad = (n: number) => String(n).padStart(2, '0');

export function pastStartQuestion(date: string, time: string, now: Date) {
  const today = todayInBeirut(now);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return;
  const daysAgo = dayNumber(today) - dayNumber(date);
  if (daysAgo > 0) {
    const elapsed = daysAgo === 1 ? 'yesterday' : `${daysAgo} days ago`;
    return `${formatDate(date, date.slice(0, 4) !== today.slice(0, 4))} was ${elapsed}. What future date should we use instead?`;
  }
  if (date === today && /^\d{2}:\d{2}(?::\d{2})?$/.test(time)) {
    const current = now.toLocaleTimeString('en-GB', { timeZone: 'Asia/Beirut', hour12: false });
    const start = time.length === 5 ? `${time}:00` : time;
    if (start < current)
      return `${time.slice(0, 5)} Beirut time has already passed today. What later time or future date should we use instead?`;
  }
}

function resolveDate(value: string, today: string) {
  if (value === 'today') return today;
  if (value === 'yesterday')
    return new Date((dayNumber(today) - 1) * DAY).toISOString().slice(0, 10);
  let date = value;
  if (!/^\d{4}-/.test(date)) {
    const month = months.findIndex((name) => value.includes(name.slice(0, 3))) + 1;
    const day = Number(value.match(/\b\d{1,2}(?!\d)/)?.[0]);
    let year = Number(value.match(/\b\d{4}\b/)?.[0]);
    if (!year) {
      year = Number(today.slice(0, 4));
      // A yearless date near New Year's can refer to the adjacent year.
      const currentMonth = Number(today.slice(5, 7));
      if (currentMonth === 1 && month === 12) year--;
      if (currentMonth === 12 && month === 1) year++;
    }
    date = `${year}-${pad(month)}-${pad(day)}`;
  }
  const parsed = dayNumber(date);
  if (Number.isFinite(parsed) && new Date(parsed * DAY).toISOString().startsWith(date)) return date;
}

function readTime(text: string) {
  const match = text.match(/^\s*(?:at\s+)?(\d{1,2})(?::([0-5]\d))?\s*(am|pm)?(?=$|[\s,.!?])/i);
  if (!match) return '';
  const [, hour, minute, period] = match;
  const hours = Number(hour);
  if (period && hours >= 1 && hours <= 12)
    return `${pad((hours % 12) + (period.toLowerCase() === 'pm' ? 12 : 0))}:${minute ?? '00'}`;
  if (!period && minute && hours <= 23) return `${pad(hours)}:${minute}`;
  return '';
}

/** Check one clearly stated start. Leave multiple dates and narrative context to the planner. */
export function pastStartInText(text: string, now: Date, question?: string) {
  if (question !== undefined && !dateQuestion.test(question)) return;
  const matches = [...text.matchAll(dates)];
  if (matches.length !== 1) return;
  const [{ 0: writtenDate, index }] = matches;
  const before = text.slice(0, index);
  const after = text.slice(index + writtenDate.length);
  if (background.test(before)) return;
  const relative = /^(?:today|yesterday)$/i.test(writtenDate);
  if (
    before.trim() &&
    !relative &&
    !/(?:\b(?:on|for)|\b(?:start|event date)\s*:)\s*$/i.test(before)
  )
    return;
  const date = resolveDate(writtenDate.toLowerCase(), todayInBeirut(now));
  if (date) return pastStartQuestion(date, readTime(after), now);
}
