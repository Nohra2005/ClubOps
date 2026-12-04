/** Frontend interview view model. HTTP mapping waits for the owner contract (#321). */
import { ApiError } from '../api/errors';
import { roles, type Member, type Role, type Source } from '../api/types';

export interface InterviewQuestion {
  id: string;
  text: string;
  why: string;
  sources: Source[];
}
export interface InterviewSubmission {
  id: string;
  interview_id: string;
  round: number;
  revision: number;
  answers: { question_id: string; text: string }[];
}
export interface HandoverInterview {
  id: string;
  club_id: string;
  term_id: string;
  role: Role;
  outgoing: Member;
  round: number;
  revision: number;
  status: 'questions' | 'done';
  preparation: 'full' | 'fallback' | 'cost_limit';
  questions: InterviewQuestion[];
  open_questions: { id: string; text: string; officer: string }[];
  /** What was sent, shown read-only once the interview is done. */
  sent_answers?: { question: string; answer: string }[];
  /** Who took the role over through Hand over now (live app); null until then. */
  successor?: { name: string; email: string } | null;
  answered_count: number;
  skipped_count: number;
  last_sent_count: number;
  last_submission_id: string | null;
  received_submissions: string[];
}

export const isInterviewRole = (value: unknown): value is Role =>
  typeof value === 'string' && value !== 'adviser' && roles.includes(value as Role);

/** A mismatched or malformed session must never replace the officer's current answers. */
export function readInterview(value: unknown, club: string, role: Role): HandoverInterview | null {
  if (value === null) return null;
  const bad = () =>
    new ApiError('The handover could not be confirmed. Your answers are still here.', 502);
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw bad();
  const v = value as HandoverInterview;
  if (
    v.club_id !== club ||
    v.role !== role ||
    !isInterviewRole(v.role) ||
    typeof v.id !== 'string' ||
    !v.id ||
    !Number.isSafeInteger(v.revision) ||
    v.revision < 1 ||
    !Number.isInteger(v.round) ||
    v.round < 1 ||
    v.round > 3 ||
    !['questions', 'done'].includes(v.status) ||
    !['full', 'fallback', 'cost_limit'].includes(v.preparation) ||
    !v.outgoing ||
    typeof v.outgoing.member_id !== 'string' ||
    typeof v.outgoing.name !== 'string' ||
    !Array.isArray(v.questions) ||
    v.questions.length > 12 ||
    new Set(v.questions.map((q) => q?.id)).size !== v.questions.length ||
    !Array.isArray(v.open_questions) ||
    (v.sent_answers !== undefined &&
      (!Array.isArray(v.sent_answers) ||
        v.sent_answers.some(
          (a) => !a || typeof a.question !== 'string' || typeof a.answer !== 'string',
        ))) ||
    !Array.isArray(v.received_submissions) ||
    !v.received_submissions.every((id) => typeof id === 'string') ||
    ![v.answered_count, v.skipped_count, v.last_sent_count].every(
      (n) => Number.isSafeInteger(n) && n >= 0,
    )
  )
    throw bad();
  for (const q of v.questions) {
    if (
      !q ||
      typeof q.id !== 'string' ||
      !q.id ||
      typeof q.text !== 'string' ||
      !q.text.trim() ||
      Array.from(q.text).length > 400 ||
      typeof q.why !== 'string' ||
      Array.from(q.why).length > 300 ||
      !Array.isArray(q.sources) ||
      q.sources.some((s) => !s || typeof s.item_id !== 'string' || typeof s.label !== 'string')
    )
      throw bad();
  }
  if (
    v.open_questions.some(
      (q) =>
        !q ||
        typeof q.id !== 'string' ||
        typeof q.text !== 'string' ||
        typeof q.officer !== 'string',
    )
  )
    throw bad();
  return v;
}

/** Drafts are scoped to a person and exact interview; text is never trimmed or sent automatically. */
export function interviewDraftKey(
  mode: string,
  club: string,
  member: string,
  interview: HandoverInterview,
) {
  return JSON.stringify([
    'clubops-interview-draft-v1',
    mode,
    club,
    member,
    interview.id,
    interview.round,
  ]);
}
export const questionFingerprint = (question: InterviewQuestion) =>
  JSON.stringify([question.id, question.text]);
export interface InterviewDraft {
  answers: Record<string, { question: string; text: string }>;
  pending?: InterviewSubmission;
}
export function readDraft(raw: string | null, interview: HandoverInterview): InterviewDraft {
  try {
    const draft = JSON.parse(raw ?? '{}') as InterviewDraft;
    const answers = Object.fromEntries(
      interview.questions.map((q) => {
        const entry = draft.answers?.[q.id];
        return [
          q.id,
          {
            question: questionFingerprint(q),
            text:
              entry?.question === questionFingerprint(q) && typeof entry.text === 'string'
                ? entry.text
                : '',
          },
        ];
      }),
    );
    const p = draft.pending;
    const pending =
      p &&
      p.interview_id === interview.id &&
      p.round === interview.round &&
      Number.isSafeInteger(p.revision) &&
      typeof p.id === 'string' &&
      Array.isArray(p.answers) &&
      p.answers.length === interview.questions.length &&
      new Set(p.answers.map((a) => a?.question_id)).size === interview.questions.length &&
      p.answers.every(
        (a) =>
          a &&
          typeof a.text === 'string' &&
          interview.questions.some((q) => q.id === a.question_id),
      )
        ? p
        : undefined;
    return { answers, pending };
  } catch {
    return { answers: {} };
  }
}
