import { describe, expect, it } from 'vitest';
import { ApiClient } from '../api/client';
import { createWorkspace } from '../api/fixtures';
import { createMockTransport, workspaceKey } from '../api/mock';
import type { KnowledgeItem } from '../api/types';
import { sourceReturn } from '../lib';
import {
  interviewDraftKey,
  questionFingerprint,
  readDraft,
  readInterview,
  type HandoverInterview,
  type InterviewSubmission,
} from './interview';
import { sampleGapQuestions, sampleInterview, submitSampleInterview } from './mockInterview';

const workspace = () => createWorkspace('running-club');
const sample = () => {
  const w = workspace();
  return sampleInterview('running-club', 'term-example', 'president', w.members[0], w.knowledge);
};
const batch = (i: HandoverInterview, count = 2): InterviewSubmission => ({
  id: crypto.randomUUID(),
  interview_id: i.id,
  round: i.round,
  revision: i.revision,
  answers: i.questions.map((q, n) => ({
    question_id: q.id,
    text:
      n < count ? `Morgan Example ${n}\nmorgan@example.com +000 123 https://example.com/club` : '',
  })),
});

describe('handover frontend state and synthetic boundaries', () => {
  it('sends optional answers once, preserves contact text and leaves skipped questions open', () => {
    const original = sample();
    const request = batch(original);
    const result = submitSampleInterview(original, request, original.outgoing);
    expect(result.statements).toEqual(request.answers.slice(0, 2).map((a) => a.text));
    expect(result.interview.open_questions).toHaveLength(3);
    expect(result.interview.answered_count).toBe(2);
    expect(result.interview.round).toBe(2);
    expect(original.round).toBe(1);
    const repeat = submitSampleInterview(result.interview, request, original.outgoing);
    expect(repeat.interview).toEqual(result.interview);
    expect(repeat.statements).toEqual([]);
  });
  it('allows skipping everything without inventing received answers', () => {
    const i = sample();
    const next = submitSampleInterview(i, batch(i, 0), i.outgoing).interview;
    expect(next.status).toBe('done');
    expect(next.answered_count).toBe(0);
    expect(next.open_questions).toHaveLength(5);
  });
  it('ends follow-ups by round three and refuses a stale revision or another officer', () => {
    let i = sample();
    expect(() => submitSampleInterview(i, { ...batch(i), revision: 99 }, i.outgoing)).toThrow(
      'changed',
    );
    expect(() => submitSampleInterview(i, batch(i), { ...i.outgoing, member_id: 'other' })).toThrow(
      'outgoing officer',
    );
    for (let n = 0; n < 3; n++) i = submitSampleInterview(i, batch(i, 12), i.outgoing).interview;
    expect(i.round).toBe(3);
    expect(i.status).toBe('done');
    expect(i.received_submissions).toHaveLength(3);
  });
  it('only uses exact club check hints; existing person, email, phone or channel prevents a missing-contact hint', () => {
    const base: KnowledgeItem = {
      item_id: 'kh-example',
      title: 'Example club partner',
      statement: 'Synthetic relationship.',
      scope: 'club',
      status: 'current',
      tab: 'contacts',
      kind: 'contact',
      last_checked: '2026-12-01',
      sources: [],
      contact: { name: '', role: '', office: '' },
      history: [],
      used_in: [],
    };
    const today = new Date('2026-12-03');
    expect(sampleGapQuestions([base], today)).toHaveLength(1);
    expect(sampleGapQuestions([{ ...base, scope: 'aub' }], today)).toEqual([]);
    for (const contact of [
      { name: 'Example person' },
      { email: 'example@example.com' },
      { phone: '+000' },
      { person: 'Example person' },
      { preferred_channel: 'Club mailbox' },
    ])
      expect(
        sampleGapQuestions([{ ...base, contact: { ...base.contact!, ...contact } }], today),
      ).toEqual([]);
  });
  it('refuses mismatched identity, duplicate questions, malformed cards and oversized output', () => {
    const i = sample();
    expect(readInterview(i, 'running-club', 'president')).toEqual(i);
    expect(() => readInterview(i, 'another-club', 'president')).toThrow('could not be confirmed');
    expect(() =>
      readInterview({ ...i, questions: [i.questions[0], i.questions[0]] }, i.club_id, i.role),
    ).toThrow();
    expect(() => readInterview({ ...i, questions: [null] }, i.club_id, i.role)).toThrow();
    expect(() =>
      readInterview(
        { ...i, questions: [{ ...i.questions[0], text: 'x'.repeat(401) }] },
        i.club_id,
        i.role,
      ),
    ).toThrow();
  });
  it('does not reuse an old answer for a changed question or another identity', () => {
    const i = sample();
    const q = i.questions[0];
    const raw = JSON.stringify({
      answers: {
        [q.id]: {
          question: questionFingerprint(q),
          text: 'morgan@example.com +000 https://example.com',
        },
      },
    });
    expect(readDraft(raw, i).answers[q.id].text).toContain('morgan@example.com');
    expect(
      readDraft(raw, { ...i, questions: [{ ...q, text: 'A different question?' }] }).answers[q.id]
        .text,
    ).toBe('');
    expect(interviewDraftKey('http', 'a', 'm', i)).not.toBe(interviewDraftKey('http', 'b', 'm', i));
    expect(interviewDraftKey('http', 'a', 'm', i)).not.toBe(interviewDraftKey('http', 'a', 'n', i));
  });
  it('returns citations to their actual screen and refuses external destinations', () => {
    expect(sourceReturn('/handover/interview/president')).toEqual({
      to: '/handover/interview/president',
      label: 'Back to handover',
    });
    expect(sourceReturn('/handover?role=treasurer').to).toBe('/handover?role=treasurer');
    expect(sourceReturn('/events/ev-example?tab=tasks').label).toBe('Back to event');
    for (const bad of [
      'https://evil.invalid',
      '//evil.invalid',
      '/\\evil.invalid',
      '/handover/../../login',
      'javascript:alert(1)',
    ])
      expect(sourceReturn(bad)).toEqual({ to: '/knowledge', label: 'Knowledge' });
  });
  it('uses the published HTTP routes and never trusts an unconfirmed start', async () => {
    const calls: string[] = [];
    const api = new ApiClient(async (path) => {
      calls.push(path);
      return path === '/handover-interviews' ? [] : null;
    }, 'http');
    expect(await api.handoverInterviews()).toEqual([]);
    expect(await api.handoverInterview('president', 'running-club')).toBeNull();
    await expect(api.startHandover('president', 'example', 'running-club')).rejects.toThrow(
      'not confirmed',
    );
    expect(calls).toEqual([
      '/handover-interviews',
      '/handover-interviews/president',
      '/handover-interviews/start',
    ]);
  });
  it('keeps mock start and Review submission idempotent without promoting any knowledge', async () => {
    const values = new Map<string, string>();
    const api = new ApiClient(
      createMockTransport(
        {
          getItem: (k) => values.get(k) ?? null,
          setItem: (k, v) => {
            values.set(k, v);
          },
        },
        { club: 'running-club', role: 'president' },
        { delay: 0 },
      ),
      'demo',
    );
    await api.changeTurnover({
      kind: 'save',
      revision: 0,
      input: {
        label: 'Synthetic next term',
        start_date: '2027-01-01',
        end_date: '2027-06-30',
        officers: [{ role: 'president', name: 'Incoming Example', email: 'incoming@example.com' }],
      },
    });
    const me = await api.me();
    const first = await api.startHandover('president', me.user.member_id, me.club.id);
    const duplicate = await api.startHandover('president', me.user.member_id, me.club.id);
    expect(duplicate.id).toBe(first.id);
    const before = JSON.parse(values.get(workspaceKey(me.club.id))!);
    const submission = batch(first);
    await api.sendHandover('president', me.club.id, submission);
    await api.sendHandover('president', me.club.id, submission);
    const after = JSON.parse(values.get(workspaceKey(me.club.id))!);
    expect(after.review.length - before.review.length).toBe(2);
    expect(
      after.review
        .slice(-2)
        .every(
          (r: { status: string; source: { kind: string } }) =>
            r.status === 'pending' && r.source.kind === 'interview',
        ),
    ).toBe(true);
    expect(after.knowledge).toEqual(before.knowledge);
  });
});
