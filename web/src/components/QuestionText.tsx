import { CircleHelp } from 'lucide-react';
import { questionLines, type QuestionLine } from './questionLines';

/** Planner question lines, rendered as text nodes, never as HTML. A question gets the shared help icon (C-59). */
export function QuestionLines({ lines }: { lines: QuestionLine[] }) {
  return lines.map((line, index) => (
    <span key={index} className={line.asks ? 'question-line asks' : 'question-line'}>
      {line.asks && <CircleHelp size={14} aria-hidden="true" className="question-mark" />}
      <span>{line.text}</span>
    </span>
  ));
}

/** A planner question, one line per question asked. */
export function QuestionText({ text }: { text: string }) {
  return <QuestionLines lines={questionLines(text)} />;
}
