import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { LimitedTextarea } from './LimitedTextarea';
import { QuestionLines } from './QuestionText';
import { answerRoom, joinAnswers, questionParts } from './questionLines';

/** The answer limit of `POST /api/runs/{id}/answer` (`AnswerBody`, 1000 characters). */
export const ANSWER_LIMIT = 1000;

/**
 * The planner's current question with its answer box. A grouped question is shown one question at a time, each
 * with its own box, and sent as one numbered answer in a single request (C-59): the contract takes one text per
 * question, the server keeps it with the whole question, and no extra model call is made. Typed answers belong to
 * the question they answer: a new question starts empty and a failed send keeps them (F-364).
 */
export function PlannerQuestion({
  text,
  pending,
  blocked,
  onAnswer,
  validateAnswer,
}: {
  text: string;
  pending?: boolean;
  blocked?: boolean;
  onAnswer: (answer: string) => void;
  validateAnswer?: (answer: string, question: string) => string | undefined;
}) {
  const found = questionParts(text);
  // Very large batches must still leave space for a real answer, not just blank placeholders.
  const fits = joinAnswers([], found.length).length < ANSWER_LIMIT;
  const parts = found.length ? (fits ? found : [found.flat()]) : [[{ text, asks: false }]];
  const many = parts.length > 1;
  const [draft, setDraft] = useState({ question: text, answers: [] as string[], index: 0 });
  const [validationError, setValidationError] = useState('');
  const { answers, index } = draft.question === text ? draft : { answers: [], index: 0 };
  const at = Math.min(index, parts.length - 1);
  const value = answers[at] ?? '';
  const update = (next: { answers?: string[]; index?: number }) =>
    setDraft({ question: text, answers, index: at, ...next });
  const field = useRef<HTMLTextAreaElement>(null);
  const moved = useRef(false);
  useEffect(() => {
    // Moving between questions puts the cursor in the new box; the first render never takes the focus.
    if (moved.current) field.current?.focus();
  }, [at]);
  const go = (next: number) => {
    moved.current = true;
    update({ index: next });
  };
  const answered = parts.filter((_, i) => answers[i]?.trim()).length;
  const sent = many ? joinAnswers(answers, parts.length) : value.trim();
  const tooLong = sent.length > ANSWER_LIMIT;
  const last = at === parts.length - 1;
  return (
    <form
      className={many ? 'agent-question many' : 'agent-question'}
      aria-label={many ? 'Questions from the planner' : 'Question from the planner'}
      onSubmit={(e) => {
        e.preventDefault();
        if (pending || blocked) return;
        // Recheck earlier answers on Send in case their date passed while this form was open.
        const indices = last ? parts.map((_, i) => i) : [at];
        for (const i of indices) {
          const question = parts[i].map((line) => line.text).join(' ');
          const error = validateAnswer?.(answers[i] ?? '', question);
          if (error) {
            setValidationError(error);
            go(i);
            field.current?.focus();
            return;
          }
        }
        if (!last) go(at + 1);
        else if (answered && !tooLong) onAnswer(sent);
      }}
    >
      {many && (
        <p className="question-progress" aria-live="polite">
          <strong>
            Question {at + 1} of {parts.length}
          </strong>
          <span>{answered} answered · leave a box empty if you don’t know yet</span>
        </p>
      )}
      <label className="field">
        <span className="question-text">
          <QuestionLines lines={parts[at] ?? []} />
        </span>
        <LimitedTextarea
          ref={field}
          readOnly={pending}
          value={value}
          onChange={(e) => {
            setValidationError('');
            const next = [...answers];
            next[at] = e.target.value;
            update({ answers: next });
          }}
          required={!many}
          maxLength={many ? answerRoom(answers, parts.length, at, ANSWER_LIMIT) : ANSWER_LIMIT}
          placeholder="Your answer"
          rows={3}
        />
      </label>
      {validationError && (
        <p role="alert" className="field-error">
          {validationError}
        </p>
      )}
      {tooLong && (
        <p className="inline-note" role="status">
          Together the answers are over {ANSWER_LIMIT} characters. Shorten one before sending.
        </p>
      )}
      <div className="form-actions question-actions">
        {many && (
          <button
            className="button"
            type="button"
            disabled={at === 0 || pending}
            onClick={() => {
              setValidationError('');
              go(at - 1);
            }}
          >
            <ArrowLeft size={15} /> Back
          </button>
        )}
        {last ? (
          <button className="button primary" disabled={pending || blocked || !answered || tooLong}>
            {pending ? 'Continuing…' : 'Answer and continue'}
          </button>
        ) : (
          <button className="button primary" disabled={pending}>
            Next question <ArrowRight size={15} />
          </button>
        )}
      </div>
    </form>
  );
}
