/**
 * The planner asks one grouped question as a single string, and that string is what is stored and matched with
 * its answer, so it is split only for display. A line ends at a "?" that ends a sentence: followed by a space or
 * the end of the text, and not inside parentheses or a quotation within the sentence ('Type "Why?" to go on.').
 * A question that is itself wholly quoted ('"Is it free?" Who pays?') still ends its line. Every other character
 * is kept. Apostrophes are not quotes ("club's").
 */
export function questionLines(text: string): { text: string; asks: boolean }[] {
  const lines: { text: string; asks: boolean }[] = [];
  const add = (part: string, asks: boolean) => {
    if (part.trim()) lines.push({ text: part.trim(), asks });
  };
  let start = 0;
  let depth = 0;
  let quote = -1; // where the open double quotation began, or -1
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === '(') depth++;
    else if (c === ')') depth = Math.max(0, depth - 1);
    else if (c === '\u201c') quote = i;
    else if (c === '\u201d') quote = -1;
    else if (c === '"') quote = quote === -1 ? i : -1;
    else if (c === '?' && depth === 0) {
      let end = i + 1;
      while (end < text.length && `?!"'\u201d\u2019`.includes(text[end])) end++;
      if (end < text.length && !/\s/.test(text[end])) continue;
      if (quote !== -1) {
        // Inside a quotation: end the line only if the quotation is the whole sentence and closes here.
        const closes = /["\u201d]/.test(text.slice(i + 1, end));
        if (!closes || text.slice(start, quote).trim()) continue;
        quote = -1;
      }
      add(text.slice(start, end), true);
      start = end;
      i = end - 1;
    }
  }
  add(text.slice(start), false);
  return lines;
}

export type QuestionLine = ReturnType<typeof questionLines>[number];

/**
 * The same lines grouped into the separate questions a person answers one at a time (C-59). Words before a
 * question stay with it as its context and words after the last one stay with the last, so no text is dropped
 * and nothing is split beyond `questionLines`. A text with one question or none is a single part.
 */
export function questionParts(text: string): QuestionLine[][] {
  const parts: QuestionLine[][] = [];
  let pending: QuestionLine[] = [];
  for (const line of questionLines(text)) {
    pending.push(line);
    if (line.asks) {
      parts.push(pending);
      pending = [];
    }
  }
  if (pending.length) {
    if (parts.length) parts[parts.length - 1].push(...pending);
    else parts.push(pending);
  }
  return parts;
}

/** Said for a question left empty, so every number in the sent answer still matches its question. */
export const NO_ANSWER = 'No answer yet.';

/**
 * The one answer the server stores with the whole question (as "Q: … A: …"): each answer numbered in the order
 * the questions were asked. Every typed character is kept; only the outer spaces of each answer are trimmed.
 */
export function joinAnswers(answers: readonly string[], count: number): string {
  return Array.from(
    { length: count },
    (_, i) => `${i + 1}. ${answers[i]?.trim() || NO_ANSWER}`,
  ).join('\n');
}

/** Characters left for answer `index` so that the joined answer stays within `limit`. */
export function answerRoom(
  answers: readonly string[],
  count: number,
  index: number,
  limit: number,
): number {
  const others = Array.from({ length: count }, (_, i) =>
    i === index ? '' : answers[i]?.trim() || NO_ANSWER,
  );
  const fixed = others.reduce((n, text, i) => n + `${i + 1}. `.length + text.length, count - 1);
  return Math.max(0, limit - fixed);
}
