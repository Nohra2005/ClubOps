/** One plain list for the Inbox: club mail (ready, read) and mail that is not club mail (skipped), newest first. */
import type { SkippedEmail, WaitingEmail } from './http-metadata';

export type MailState = 'ready' | 'read' | 'skipped';

export interface MailRow {
  id: string;
  subject: string;
  date: string | null;
  forwardedBy: string | null;
  state: MailState;
  /** Passed the free checks, so it is mail for this club. Skipped mail is not. */
  clubMail: boolean;
  reason?: string;
}

/** Gmail ids grow with arrival time and have one length, so a longer or later id is newer. */
function newer(a: string, b: string): number {
  return a.length !== b.length ? b.length - a.length : b < a ? -1 : b > a ? 1 : 0;
}

export function mergeMail(
  waiting: WaitingEmail[],
  read: WaitingEmail[],
  skipped: SkippedEmail[],
): MailRow[] {
  const club = (mail: WaitingEmail, state: MailState): MailRow => ({
    id: mail.id,
    subject: mail.subject,
    date: mail.date,
    forwardedBy: mail.forwarded_by,
    state,
    clubMail: true,
  });
  const rows: MailRow[] = [
    ...waiting.map((mail) => club(mail, 'ready')),
    ...read.map((mail) => club(mail, 'read')),
    ...skipped.map((mail): MailRow => ({
      id: mail.id,
      subject: mail.subject,
      date: null,
      forwardedBy: null,
      state: 'skipped',
      clubMail: false,
      reason: mail.reason,
    })),
  ];
  // an id is in one list only; if a refresh catches one in two, the more advanced state wins
  const rank: Record<MailState, number> = { ready: 0, skipped: 0, read: 1 };
  const byId = new Map<string, MailRow>();
  for (const row of rows) {
    const old = byId.get(row.id);
    if (!old || rank[row.state] > rank[old.state]) byId.set(row.id, row);
  }
  return [...byId.values()].sort((a, b) => newer(a.id, b.id));
}

export interface MailChanges {
  /** New club mail that is waiting for a read. */
  arrived: MailRow[];
  /** Mail that was read since the last look (by the daily read or a click), including mail read on arrival. */
  nowRead: MailRow[];
  /** New mail the free checks skipped. */
  ignored: MailRow[];
}

/** What changed between two looks at the list. The first look (no `before`) reports nothing. */
export function mailChanges(before: MailRow[] | undefined, after: MailRow[]): MailChanges {
  if (!before) return { arrived: [], nowRead: [], ignored: [] };
  const old = new Map(before.map((row) => [row.id, row]));
  return {
    arrived: after.filter((row) => row.state === 'ready' && !old.has(row.id)),
    nowRead: after.filter((row) => row.state === 'read' && old.get(row.id)?.state !== 'read'),
    ignored: after.filter((row) => row.state === 'skipped' && !old.has(row.id)),
  };
}

export function changeNotice({ arrived, nowRead, ignored }: MailChanges): string | undefined {
  const parts: string[] = [];
  if (nowRead.length)
    parts.push(
      `${count(nowRead.length)} read. Check the facts in Knowledge and Review: “${nowRead[0].subject || '(No subject)'}”${nowRead.length > 1 ? ' and more' : ''}.`,
    );
  if (arrived.length)
    parts.push(
      `${count(arrived.length)} waiting to be read: “${arrived[0].subject || '(No subject)'}”${arrived.length > 1 ? ' and more' : ''}.`,
    );
  if (ignored.length) parts.push(`${count(ignored.length)} skipped (not club mail).`);
  return parts.length ? `New email: ${parts.join(' ')}` : undefined;
}

function count(n: number): string {
  return n === 1 ? '1 email' : `${n} emails`;
}
