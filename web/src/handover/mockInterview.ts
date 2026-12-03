/** Scripted synthetic practice only. No model, extraction, notification or live HTTP claim. */
import { ApiError } from '../api/errors';
import type { KnowledgeItem, Member, Role } from '../api/types';
import type { HandoverInterview, InterviewQuestion, InterviewSubmission } from './interview';

const questions: Partial<Record<Role, string[]>> = {
  president: [
    'Which club decision still needs a follow-up next term?',
    'Who are your main club partner contacts, and what is the best way to reach them?',
    'What did you learn about coordinating the cabinet?',
    'Which club commitment should the next president pick up first?',
    'What would you do differently when starting the next term?',
  ],
  treasurer: [
    'Where do you keep the club expense tracker and receipts?',
    'Which reimbursement is still waiting, and who should follow it up?',
    'Who should the next treasurer contact at your usual suppliers?',
    'Which club expense was easiest to underestimate?',
    'What should the next treasurer check before their first event?',
  ],
  events: [
    'Which part of preparing your last club event took longer than expected?',
    'Who should the next officer contact about your usual club meeting place?',
    'What equipment does the club already have, and where is it kept?',
    'Which upcoming club activity still needs preparation?',
    'What would you change about coordinating volunteers?',
  ],
};
const general = [
  'What club work should your successor pick up first?',
  'Who helped you most in this role, and how can your successor reach them?',
  'Where do you keep the club files used in this role?',
  'What did you learn that is not written in those files?',
  'What would make the first month easier for the next officer?',
];

/** Exact synthetic check hints, never a substitute for the owner's real gap/planner implementation. */
export function sampleGapQuestions(
  knowledge: KnowledgeItem[],
  today = new Date(),
): InterviewQuestion[] {
  return knowledge
    .filter((k) => k.scope === 'club' && k.status !== 'retired')
    .flatMap((k) => {
      const checked = Date.parse(k.last_checked + 'T00:00:00Z');
      const contact = k.contact as
        | (NonNullable<KnowledgeItem['contact']> & { person?: string; preferred_channel?: string })
        | undefined;
      const missingContact =
        k.tab === 'contacts' &&
        contact &&
        ![
          contact.name,
          contact.person,
          contact.email,
          contact.phone,
          contact.preferred_channel,
        ].some((s) => s?.trim());
      const stale =
        Number.isFinite(checked) && today.getTime() - checked > 365 * 24 * 60 * 60 * 1000;
      if (!missingContact && !stale) return [];
      return [
        {
          id: `check-${k.item_id}`,
          text: missingContact
            ? `Who can the next officer contact about ${k.title}?`
            : `Is ${k.title} still current, and what has changed?`,
          why: missingContact
            ? 'This club relationship has no recorded contact or channel.'
            : 'This club information has not been checked in over a year.',
          sources:
            k.status === 'current'
              ? [{ item_id: k.item_id, label: k.title, quote: k.statement }]
              : [],
        },
      ];
    })
    .slice(0, 12);
}

export function sampleInterview(
  club: string,
  term: string,
  role: Role,
  outgoing: Member,
  knowledge: KnowledgeItem[],
  preparation: HandoverInterview['preparation'] = 'full',
): HandoverInterview {
  const local = knowledge.find(
    (k) => k.scope === 'club' && k.status === 'current' && k.sources.length,
  );
  const cards: InterviewQuestion[] = (questions[role] ?? general).map((text, i) => ({
    id: `sample-${role}-${i + 1}`,
    text:
      i === 0 && local
        ? `What should your successor know about ${local.title} beyond what is recorded?`
        : text,
    why:
      i === 0
        ? 'The next officer needs a clear starting point.'
        : 'This is practical club experience that may not be written down.',
    sources:
      i === 0 && local
        ? [{ item_id: local.item_id, label: local.title, quote: local.statement }]
        : [],
  }));
  return {
    id: crypto.randomUUID(),
    club_id: club,
    term_id: term,
    role,
    outgoing: structuredClone(outgoing),
    round: 1,
    revision: 1,
    status: 'questions',
    preparation,
    questions: preparation === 'full' ? cards : sampleGapQuestions(knowledge),
    open_questions: [],
    answered_count: 0,
    skipped_count: 0,
    last_sent_count: 0,
    last_submission_id: null,
    received_submissions: [],
  };
}

export function submitSampleInterview(
  original: HandoverInterview,
  submission: InterviewSubmission,
  actor: Member,
) {
  if (actor.member_id !== original.outgoing.member_id)
    throw new ApiError('These questions are for the outgoing officer named on this handover.', 403);
  if (original.received_submissions.includes(submission.id))
    return { interview: original, statements: [] as string[] };
  if (
    original.status !== 'questions' ||
    submission.interview_id !== original.id ||
    submission.revision !== original.revision ||
    submission.round !== original.round
  )
    throw new ApiError('This handover changed. Check the saved status before sending again.', 409);
  if (
    submission.answers.length !== original.questions.length ||
    new Set(submission.answers.map((a) => a.question_id)).size !== original.questions.length ||
    submission.answers.some(
      (a) =>
        typeof a.text !== 'string' ||
        a.text.length > 5000 ||
        !original.questions.some((q) => q.id === a.question_id),
    )
  )
    throw new ApiError('Check the answers before sending them.', 422);
  const next = structuredClone(original);
  const statements: string[] = [];
  for (const q of original.questions) {
    const text = submission.answers.find((a) => a.question_id === q.id)!.text;
    if (text.trim()) statements.push(text);
    else next.open_questions.push({ id: q.id, text: q.text, officer: original.outgoing.name });
  }
  next.answered_count += statements.length;
  next.skipped_count += original.questions.length - statements.length;
  next.last_sent_count = statements.length;
  next.last_submission_id = submission.id;
  next.received_submissions.push(submission.id);
  next.revision++;
  if (statements.length && original.round < 3 && original.preparation === 'full') {
    next.round++;
    next.questions = [
      {
        id: `sample-${original.role}-followup-${next.round}`,
        text:
          next.round === 2
            ? 'What should the next officer do first with the information you shared?'
            : 'Is there one final contact, link or open commitment they should keep?',
        why: 'A practical next step makes your answers easier to use.',
        sources: [],
      },
    ];
  } else {
    next.status = 'done';
    next.questions = [];
  }
  return { interview: next, statements };
}
