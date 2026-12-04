import { describe, expect, it } from 'vitest';
import {
  actionLabel,
  isAdminMe,
  readAdminGmail,
  readClubDetail,
  readOverview,
  readRequest,
  reasonOk,
  targetLabel,
} from './model';
import { requestStatusText } from './landing';

const request = {
  id: 'req-1',
  email: 'founder@example.org',
  name: 'Synthetic Founder',
  club_name: 'Synthetic Chess',
  club_id: 'synthetic-chess',
  created_at: '2026-12-04T09:00:00+00:00',
  status: 'rejected',
  decided_at: '2026-12-04T10:00:00+00:00',
  decided_by: 'admin@example.org',
  reason: 'Duplicate club.',
  email_status: 'failed',
  email_problem: 'Sending is not allowed yet.',
};

describe('admin model (J-38)', () => {
  it('tells an admin session from a member session', () => {
    expect(isAdminMe({ kind: 'admin', user: { email: 'a@example.org' } })).toBe(true);
    expect(isAdminMe({ kind: 'member', user: { email: 'a@example.org' } })).toBe(false);
    expect(isAdminMe(null)).toBe(false);
  });

  it('reads a decided request with its reason and e-mail outcome', () => {
    const row = readRequest(request);
    expect(row.status).toBe('rejected');
    expect(row.reason).toBe('Duplicate club.');
    expect(row.email_status).toBe('failed');
    expect(row.email_problem).toBe('Sending is not allowed yet.');
  });

  it('refuses an unknown status instead of showing a broken row', () => {
    expect(() => readRequest({ ...request, status: 'maybe' })).toThrow();
    expect(() => readRequest({ ...request, email_status: 'queued' })).toThrow();
  });

  it('reads a club with its cabinet and roles', () => {
    const club = readClubDetail({
      id: 'synthetic-chess',
      name: 'Synthetic Chess',
      status: 'active',
      created_at: null,
      archived_at: null,
      archive_reason: null,
      president: null,
      cabinet_size: 1,
      logo: false,
      cabinet: [
        {
          member_id: 'm-1',
          name: 'Synthetic P',
          email: 'p@example.org',
          role: 'president',
          role_key: 'president',
          role_name: 'President',
        },
      ],
      roles: [{ key: 'president', name: 'President', holders: 1, base: true }],
    });
    expect(club.cabinet[0].role_name).toBe('President');
    expect(club.roles[0].holders).toBe(1);
  });

  it('reads the overview counts and refuses a negative count', () => {
    const counts = { active_clubs: 2, archived_clubs: 1, pending_requests: 3, cabinet_accounts: 9 };
    expect(readOverview({ counts, recent: [] }).counts.pending_requests).toBe(3);
    expect(() => readOverview({ counts: { ...counts, active_clubs: -1 }, recent: [] })).toThrow();
  });

  it('reads whether the inbox may send', () => {
    expect(
      readAdminGmail({ state: 'connected', can_connect: true, can_send: false }).can_send,
    ).toBe(false);
  });

  it('labels activity plainly', () => {
    expect(actionLabel('archive_club')).toBe('Archived a club');
    expect(actionLabel('something_new')).toBe('something new');
    expect(targetLabel('club:running-club/m-x')).toBe('running-club');
    expect(targetLabel('request:req-1')).toBe('request req-1');
  });

  it('needs a reason of 3 to 500 characters', () => {
    expect(reasonOk('  no ')).toBe(false);
    expect(reasonOk('Duplicate club.')).toBe(true);
    expect(reasonOk('x'.repeat(501))).toBe(false);
  });

  it('tells a requester where their request stands', () => {
    expect(requestStatusText({ status: 'pending', club_name: 'Chess', reason: null })).toContain(
      'waiting for the ClubOps admin',
    );
    expect(
      requestStatusText({ status: 'rejected', club_name: 'Chess', reason: 'Duplicate club.' }),
    ).toContain('Reason: Duplicate club.');
  });
});
