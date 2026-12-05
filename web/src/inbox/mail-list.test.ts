import { describe, expect, it } from 'vitest';
import { changeNotice, mailChanges, mergeMail } from './mail-list';

const mail = (id: string, subject = id) => ({ id, subject, date: null, forwarded_by: null });
const skip = (id: string, reason = 'not_osa') => ({ id, subject: id, reason, why: '' });

describe('mergeMail', () => {
  it('puts the newest first across all three lists and marks club mail', () => {
    const rows = mergeMail([mail('18b')], [mail('18d')], [skip('18c')]);
    expect(rows.map((row) => [row.id, row.state, row.clubMail])).toEqual([
      ['18d', 'read', true],
      ['18c', 'skipped', false],
      ['18b', 'ready', true],
    ]);
  });
  it('treats a longer id as newer and keeps the more advanced state of one id', () => {
    const rows = mergeMail([mail('99'), mail('a')], [mail('a')], []);
    expect(rows.map((row) => [row.id, row.state])).toEqual([
      ['99', 'ready'],
      ['a', 'read'],
    ]);
  });
});

describe('mailChanges', () => {
  const before = mergeMail([mail('1'), mail('2')], [], []);
  it('reports nothing on the first look', () => {
    expect(mailChanges(undefined, before)).toEqual({ arrived: [], nowRead: [], ignored: [] });
  });
  it('reports arrived, read and skipped mail once', () => {
    const after = mergeMail([mail('3')], [mail('1')], [skip('4')]);
    const changes = mailChanges(before, after);
    expect(changes.arrived.map((r) => r.id)).toEqual(['3']);
    expect(changes.nowRead.map((r) => r.id)).toEqual(['1']);
    expect(changes.ignored.map((r) => r.id)).toEqual(['4']);
    expect(mailChanges(after, after)).toEqual({ arrived: [], nowRead: [], ignored: [] });
  });
  it('says plainly what happened, and nothing when nothing changed', () => {
    const after = mergeMail([mail('3', 'Venue form')], [mail('1', 'Deadline')], []);
    const text = changeNotice(mailChanges(before, after));
    expect(text).toContain('1 email read. Check the facts');
    expect(text).toContain('1 email waiting to be read');
    expect(changeNotice(mailChanges(after, after))).toBeUndefined();
  });
});
