/**
 * The planner asks one grouped question as a single string, and that string is what is stored and matched with
 * its answer, so it is split only for display. A line ends at a "?" that ends a sentence: followed by a space or
 * the end of the text, and not inside parentheses. Every other character is kept.
 */
export function questionLines(text: string): { text: string; asks: boolean }[] {
  const lines: { text: string; asks: boolean }[] = [];
  const add = (part: string, asks: boolean) => {
    if (part.trim()) lines.push({ text: part.trim(), asks });
  };
  let start = 0;
  let depth = 0;
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '(') depth++;
    else if (text[i] === ')') depth = Math.max(0, depth - 1);
    else if (text[i] === '?' && depth === 0) {
      let end = i + 1;
      while (end < text.length && `?!"'\u201d\u2019`.includes(text[end])) end++;
      if (end < text.length && !/\s/.test(text[end])) continue;
      add(text.slice(start, end), true);
      start = end;
      i = end - 1;
    }
  }
  add(text.slice(start), false);
  return lines;
}
