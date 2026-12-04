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
import { PlannerQuestion } from './PlannerQuestion';
import { QuestionText } from './QuestionText';
import { questionParts } from './questionLines';

export function AgentSteps({
  run,
  pending,
  error,
  onAnswer,
  validateAnswer,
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
  validateAnswer?: (answer: string, question: string) => string | undefined;
  onContinue?: () => void;
  onStop?: () => void;
  folded?: boolean;
  resumeSameRun?: boolean;
  connectionPaused?: boolean;
  onCheckStatus?: () => void;
  unconfirmedAction?: 'answer' | 'continue';
}) {
  // A passing outage keeps the run; only the live API resumes the same run (F-614).
  const dropped = Boolean(onContinue && resumeSameRun && run.steps.at(-1)?.tool === 'reach-model');
  // The question being answered is shown once, in the answer form; its step only points there (C-59, F-581).
  const asking = run.question?.kind === 'text' && onAnswer ? run.question.text : undefined;
  const askedCount = asking === undefined ? 0 : questionParts(asking).length;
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
            {run.steps.map((step, index) => {
              // A refused attempt the planner then got past is a retry, not a failure (the plan is fine).
              const retried =
                step.state === 'failed' &&
                run.steps.slice(index + 1).some((s) => s.state === 'done');
              return (
                <li key={step.n} className={retried ? 'step-retried' : `step-${step.state}`}>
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
                    {step.state === 'question' && step.text === asking ? (
                      <span className="step-awaiting">
                        {askedCount > 1
                          ? `Asked you ${askedCount} questions. Answer them below.`
                          : 'Asked you a question. Answer it below.'}
                      </span>
                    ) : step.state === 'question' ||
                      (step.tool === 'ask-user' && step.state === 'done') ? (
                      <QuestionText text={step.text} />
                    ) : (
                      step.text
                    )}
                  </div>
                  {step.state === 'not_done' && <small>Not done</small>}
                  {step.state === 'failed' && <small>{retried ? 'Retried' : 'Failed'}</small>}
                </li>
              );
            })}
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
          {asking !== undefined && onAnswer && (
            <PlannerQuestion
              key={`${run.run_id}:${run.steps.filter((step) => step.state === 'question').at(-1)?.n ?? run.steps_used}`}
              text={asking}
              pending={pending}
              blocked={Boolean(unconfirmedAction)}
              onAnswer={onAnswer}
              validateAnswer={validateAnswer}
            />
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
