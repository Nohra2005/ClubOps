import { questionLines } from './questionLines';

/** A planner question, one line per question asked. Rendered as text nodes, never as HTML. */
export function QuestionText({ text }: { text: string }) {
  return questionLines(text).map((line, index) => (
    <span key={index} className="question-line">
      {line.asks && <span aria-hidden="true">❓</span>}
      {line.text}
    </span>
  ));
}
