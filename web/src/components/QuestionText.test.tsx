import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { readAgentRun } from '../api/contract-responses';
import { AgentSteps } from './AgentSteps';
import { questionLines } from './questionLines';

const grouped =
  'Is it for AUB students only or are outside guests welcome? About how many people do you expect? ' +
  'How are costs covered (club account, sponsor, each person pays, or no expenses)? ' +
  'Do you need tables, chairs or tents?';
const asked = [
  'Is it for AUB students only or are outside guests welcome?',
  'About how many people do you expect?',
  'How are costs covered (club account, sponsor, each person pays, or no expenses)?',
  'Do you need tables, chairs or tents?',
];

// The shape the server already stores and sends: the whole question in one step's text.
const storedRun = (status: string, state: string, text: string) =>
  readAgentRun(
    {
      run_id: 'run-synthetic',
      club_id: 'club-synthetic',
      status,
      steps: [{ n: 1, tool: 'ask-user', text, state }],
      steps_used: 1,
      step_limit: 60,
      cost_usd: '0.001',
      cost_limit_usd: '0.05',
      event_id: 'ev-synthetic',
    },
    'run-synthetic',
  );

describe('planner question lines (F-422)', () => {
  it('puts each question on its own line with its wording unchanged', () => {
    expect(questionLines(grouped)).toEqual(asked.map((text) => ({ text, asks: true })));
  });

  it.each([
    'Which room (Hall A? Hall B?) should we use?',
    'Is the page at example.test/form?id=1 the right one?',
    'What time does it start, and will there be posters?',
    'Type "Why?" to continue, then say yes?',
    'Should the poster say “Are you ready?” or just the date?',
  ])('does not split inside parentheses, links, quotations or a single question: %s', (text) => {
    expect(questionLines(text)).toEqual([{ text, asks: true }]);
  });

  it('still ends a line at a question that is wholly quoted', () => {
    expect(questionLines('"Is entry free?" Who covers costs?')).toEqual([
      { text: '"Is entry free?"', asks: true },
      { text: 'Who covers costs?', asks: true },
    ]);
    expect(questionLines("Is it the club's own event? Who pays?")).toEqual([
      { text: "Is it the club's own event?", asks: true },
      { text: 'Who pays?', asks: true },
    ]);
  });

  it('keeps words that are not a question, without the mark', () => {
    expect(questionLines('Where is it? Leave it open if unsure.')).toEqual([
      { text: 'Where is it?', asks: true },
      { text: 'Leave it open if unsure.', asks: false },
    ]);
    expect(questionLines('Add the day')).toEqual([{ text: 'Add the day', asks: false }]);
    expect(questionLines('')).toEqual([]);
  });

  it.each([
    ['waiting_for_user', 'question', 2],
    ['done', 'done', 1],
  ])('formats a stored run that is %s', (status, state, places) => {
    const html = renderToStaticMarkup(
      <AgentSteps run={storedRun(status, state, grouped)} onAnswer={() => {}} />,
    );
    expect(html.match(/class="question-line"/g)).toHaveLength(asked.length * places);
    expect(html).toContain(
      '<span aria-hidden="true">❓</span>About how many people do you expect?',
    );
  });

  it('leaves a declined ask-user line as it is', () => {
    const run = storedRun('done', 'failed', "Using the cabinet's earlier answer");
    expect(renderToStaticMarkup(<AgentSteps run={run} />)).not.toContain('question-line');
  });

  it('shows markup in a question as text', () => {
    const run = storedRun('waiting_for_user', 'question', '<img src=x onerror=alert(1)> Where?');
    const html = renderToStaticMarkup(<AgentSteps run={run} onAnswer={() => {}} />);
    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;img');
  });
});
