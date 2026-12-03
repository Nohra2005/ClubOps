import { readFileSync } from 'node:fs';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { readAgentRun } from '../api/contract-responses';
import { AgentSteps } from './AgentSteps';
import { ANSWER_LIMIT } from './PlannerQuestion';
import { NO_ANSWER, answerRoom, joinAnswers, questionLines, questionParts } from './questionLines';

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
// The grouped question from the C-59 report, word for word (synthetic event).
const reported =
  'What is the event’s title, and where will the run start and the breakfast be held? Is it for AUB students ' +
  'only or are outside guests welcome? About how many people do you expect, and is entry free? Do you need ' +
  'tables, chairs or tents, and what food besides the 40 free coffees will be served?';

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
const count = (html: string, part: string) => html.split(part).length - 1;
// React escapes the apostrophe in static markup.
const inMarkup = (text: string) => text.replace(/'/g, '&#x27;');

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

  it('marks questions with the shared icon, not an emoji (C-59)', () => {
    const run = storedRun('done', 'done', grouped);
    const html = renderToStaticMarkup(<AgentSteps run={run} />);
    expect(html).not.toContain('❓');
    expect(count(html, 'question-mark"')).toBe(asked.length);
  });

  it('never colours an open question like an error (F-431)', () => {
    const styles = readFileSync(new URL('../styles.css', import.meta.url), 'utf8');
    const rules = [...styles.matchAll(/([^{}]*(?:step-question|question-)[^{}]*)\{([^}]*)\}/g)];
    expect(rules.length).toBeGreaterThan(0);
    for (const [, , body] of rules) expect(body).not.toContain('--red');
  });

  it('shows a held-back self-check as a completed step, not a failure (F-430)', () => {
    const run = storedRun('done', 'done', 'Checked before finishing: 2 open points found');
    expect(renderToStaticMarkup(<AgentSteps run={run} />)).not.toContain('Failed');
    const broken = storedRun('done', 'failed', 'Those facts do not fit together');
    expect(renderToStaticMarkup(<AgentSteps run={broken} />)).toContain('<small>Failed</small>');
  });

  it('shows a refused attempt the planner got past as retried, not failed', () => {
    const run = readAgentRun(
      {
        run_id: 'run-synthetic',
        club_id: 'club-synthetic',
        status: 'done',
        steps: [
          { n: 1, tool: 'plan-tasks', text: 'Choosing habit steps', state: 'failed' },
          { n: 2, tool: 'plan-tasks', text: 'Choosing habit steps', state: 'done' },
        ],
        steps_used: 2,
        step_limit: 60,
        cost_usd: '0.002',
        cost_limit_usd: '0.05',
        event_id: 'ev-synthetic',
      },
      'run-synthetic',
    );
    const html = renderToStaticMarkup(<AgentSteps run={run} />);
    expect(html).toContain('<small>Retried</small>');
    expect(html).not.toContain('Failed');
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

describe('separate planner questions (C-59, F-581)', () => {
  it('splits the reported question into four questions without changing a character', () => {
    const parts = questionParts(reported);
    expect(parts).toHaveLength(4);
    expect(parts.map((lines) => lines.map((line) => line.text).join(' ')).join(' ')).toBe(reported);
    // Lists joined by commas or "and" inside one question stay in that question.
    expect(parts[3]).toEqual([
      {
        text: 'Do you need tables, chairs or tents, and what food besides the 40 free coffees will be served?',
        asks: true,
      },
    ]);
  });

  it('keeps words after the last question with that question', () => {
    expect(questionParts('Thanks. Where is it? When? Leave it open if unsure.')).toEqual([
      [{ text: 'Thanks. Where is it?', asks: true }],
      [
        { text: 'When?', asks: true },
        { text: 'Leave it open if unsure.', asks: false },
      ],
    ]);
    expect(questionParts('Add the day')).toEqual([[{ text: 'Add the day', asks: false }]]);
    expect(questionParts('Which room (Hall A? Hall B?) should we use?')).toHaveLength(1);
  });

  it('sends every answer numbered in the order asked, and says which were left empty', () => {
    expect(joinAnswers(['  AUB students only ', '', 'About 60\nmaybe 70'], 4)).toBe(
      `1. AUB students only\n2. ${NO_ANSWER}\n3. About 60\nmaybe 70\n4. ${NO_ANSWER}`,
    );
  });

  it('keeps the joined answer within the answer limit', () => {
    const answers = ['a'.repeat(400), 'b'.repeat(300)];
    const room = answerRoom(answers, 3, 2, ANSWER_LIMIT);
    expect(joinAnswers([...answers, 'c'.repeat(room)], 3)).toHaveLength(ANSWER_LIMIT);
    expect(answerRoom(['x'.repeat(2000), ''], 2, 1, ANSWER_LIMIT)).toBe(0);
  });

  it('shows the current question once, in the answer form, and points to it from the steps', () => {
    const run = storedRun('waiting_for_user', 'question', reported);
    const html = renderToStaticMarkup(<AgentSteps run={run} onAnswer={() => {}} />);
    const first =
      'What is the event’s title, and where will the run start and the breakfast be held?';
    expect(count(html, first)).toBe(1);
    // Only the current question of the four is on screen; the rest come one at a time.
    expect(count(html, 'class="question-line asks"')).toBe(1);
    expect(html).toContain('Asked you 4 questions. Answer them below.');
    expect(html).toContain('Question 1 of 4');
    expect(html).toContain('Next question');
    expect(html).not.toContain('Answer and continue');
    expect(html).toContain('placeholder="Your answer"');
  });

  it('keeps the one-box form for a single question', () => {
    const run = storedRun('waiting_for_user', 'question', 'Will there be prizes?');
    const html = renderToStaticMarkup(<AgentSteps run={run} onAnswer={() => {}} />);
    expect(count(html, 'Will there be prizes?')).toBe(1);
    expect(html).toContain('Asked you a question. Answer it below.');
    expect(html).toContain('Answer and continue');
    expect(html).not.toContain('Question 1 of');
    expect(html).toContain('maxLength="1000"');
  });

  it('keeps the full question in the steps when there is no answer form', () => {
    const html = renderToStaticMarkup(
      <AgentSteps run={storedRun('waiting_for_user', 'question', grouped)} folded />,
    );
    for (const line of asked) expect(count(html, inMarkup(line))).toBe(1);
    expect(html).not.toContain('Answer them below');
  });

  it('keeps answered questions inspectable in full in the history', () => {
    const html = renderToStaticMarkup(
      <AgentSteps run={storedRun('done', 'done', reported)} onAnswer={() => {}} />,
    );
    for (const lines of questionParts(reported)) expect(html).toContain(inMarkup(lines[0].text));
    expect(html).not.toContain('agent-question');
  });
});
