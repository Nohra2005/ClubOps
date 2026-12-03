import { useState } from 'react';
import {
  AlertCircle,
  Check,
  ChevronDown,
  Circle,
  LoaderCircle,
  MessageCircle,
  Square,
} from 'lucide-react';
import type { AgentRun } from '../api/types';
import { ErrorNotice, FallbackNotice } from './ui';
import { AiActivity } from './AiActivity';
import { LimitedTextarea } from './LimitedTextarea';
import { QuestionText } from './QuestionText';

export function AgentSteps({
  run,
  pending,
  error,
  onAnswer,
  onContinue,
  onStop,
  folded = false,
  resumeSameRun = false,
  connectionPaused = false,
  onCheckStatus,
  unconfirmedAction,
}: {
  run: AgentRun;
  pending?: boolean;
  error?: string;
  onAnswer?: (answer: string) => void;
  onContinue?: () => void;
  onStop?: () => void;
  folded?: boolean;
  resumeSameRun?: boolean;
  connectionPaused?: boolean;
  onCheckStatus?: () => void;
  unconfirmedAction?: 'answer' | 'continue';
}) {
  // The typed text belongs to the question it answers: a new question starts with an empty box, and a failed
  // send keeps the text (F-364).
  const asked = run.question?.text ?? '';
  // A passing outage keeps the run; only the live API resumes the same run (F-614).
  const dropped = Boolean(onContinue && resumeSameRun && run.steps.at(-1)?.tool === 'reach-model');
  const [draft, setDraft] = useState({ question: asked, text: '' });
  const answer = draft.question === asked ? draft.text : '';
  const setAnswer = (text: string) => setDraft({ question: asked, text });
  return (
    <section className="agent-panel">
      <details
        open={
          !folded ||
          run.status === 'working' ||
          run.status === 'waiting_for_user' ||
          run.status === 'limit_reached' ||
          run.status === 'stopped' ||
          run.status === 'failed'
        }
      >
        <summary>
          <span className="agent-icon">
            <Circle size={15} />
          </span>
          <span>
            {connectionPaused
              ? 'Plan status unavailable'
              : run.status === 'working'
                ? 'Building your plan'
                : 'How this plan was made'}
            <small>
              {run.steps_used} steps · ${run.cost_usd.toFixed(3)} of ${run.cost_limit_usd ?? 0.05}
            </small>
          </span>
          <ChevronDown size={16} />
        </summary>
        <div className="agent-content">
          <ol className="agent-steps">
            {run.steps.map((step) => (
              <li key={step.n} className={`step-${step.state}`}>
                <span>
                  {step.state === 'done' ? (
                    <Check size={13} />
                  ) : step.state === 'running' ? (
                    <LoaderCircle size={14} className={connectionPaused ? '' : 'spin'} />
                  ) : step.state === 'question' ? (
                    <MessageCircle size={13} />
                  ) : (
                    <Square size={11} />
                  )}
                </span>
                <div>
                  {step.state === 'question' ||
                  (step.tool === 'ask-user' && step.state === 'done') ? (
                    <QuestionText text={step.text} />
                  ) : (
                    step.text
                  )}
                </div>
                {step.state === 'not_done' && <small>Not done</small>}
                {step.state === 'failed' && <small>Failed</small>}
              </li>
            ))}
          </ol>
          {!connectionPaused && (run.status === 'working' || pending) && (
            <AiActivity
              label={
                pending && run.status === 'waiting_for_user'
                  ? 'Sending your answer…'
                  : 'Working on your plan…'
              }
            />
          )}
          {run.question?.kind === 'text' && onAnswer && (
            <form
              className="agent-question"
              onSubmit={(e) => {
                e.preventDefault();
                if (answer.trim()) onAnswer(answer.trim());
              }}
            >
              <label className="field">
                <span>
                  <QuestionText text={run.question.text} />
                </span>
                <LimitedTextarea
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  required
                  maxLength={1000}
                  placeholder="Your answer"
                  rows={3}
                />
              </label>
              <button
                className="button primary"
                disabled={pending || Boolean(unconfirmedAction) || !answer.trim()}
              >
                {pending ? 'Continuing…' : 'Answer and continue'}
              </button>
            </form>
          )}
          {(unconfirmedAction || (error && run.question?.kind === 'text')) && onCheckStatus && (
            <div className="inline-note" role="status">
              {unconfirmedAction === 'continue'
                ? 'The continuation may have reached the server. Check the plan status before requesting another allowance.'
                : 'Your answer may have reached the server. Check the plan status before sending it again.'}{' '}
              <button
                className="text-button"
                type="button"
                disabled={pending}
                onClick={onCheckStatus}
              >
                Check plan status
              </button>
            </div>
          )}
          {run.status === 'limit_reached' && (
            <div className="limit-note">
              <AlertCircle size={18} />
              <div>
                <strong>This run reached its limit.</strong>
                <p>
                  {resumeSameRun
                    ? 'Your partial plan is here. Continue gives this run another allowance of up to $0.05. Stop here leaves the run paused.'
                    : 'Your partial plan is here. Continue starts a new run with another allowance of up to $0.05.'}
                </p>
                <div className="form-actions">
                  {onContinue && (
                    <button
                      className="button primary"
                      onClick={onContinue}
                      disabled={pending || Boolean(unconfirmedAction)}
                    >
                      {resumeSameRun ? 'Continue planning' : 'Continue · new run'}
                    </button>
                  )}
                  {onStop && (
                    <button className="button" onClick={onStop} disabled={pending}>
                      Stop here
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}
          {run.status === 'stopped' && (
            <p className="inline-note">Stopped here. Your partial plan is saved as a draft.</p>
          )}
          {run.status === 'failed' && dropped && (
            <div className="limit-note">
              <AlertCircle size={18} />
              <div>
                <strong>The AI service could not be reached.</strong>
                <p>Your progress is kept. Try again resumes this run within its limit.</p>
                <div className="form-actions">
                  <button
                    className="button primary"
                    onClick={onContinue}
                    disabled={pending || Boolean(unconfirmedAction)}
                  >
                    Try again
                  </button>
                </div>
              </div>
            </div>
          )}
          {run.status === 'failed' && !dropped && (
            <ErrorNotice message="This run failed. Your partial plan has not been approved. Go back to Events to try again." />
          )}
          {run.fallback && <FallbackNotice />}
          <ErrorNotice message={error} />
        </div>
      </details>
    </section>
  );
}
