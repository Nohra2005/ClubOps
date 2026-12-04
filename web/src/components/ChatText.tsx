import type { ReactNode } from 'react';
import { Linkified } from './Linkified';

type Block =
  | { kind: 'p'; lines: string[] }
  | { kind: 'ul'; items: string[] }
  | { kind: 'ol'; start: number; items: string[] };

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*(\d{1,3})[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,4}\s+(.*)$/;

/** Group a reply's lines into paragraphs, bullet lists and numbered lists. */
export function chatBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const raw of text.replace(/\r\n?/g, '\n').split('\n')) {
    const last = blocks.at(-1);
    const bullet = BULLET.exec(raw);
    const numbered = NUMBERED.exec(raw);
    if (bullet) {
      if (last?.kind === 'ul') last.items.push(bullet[1]);
      else blocks.push({ kind: 'ul', items: [bullet[1]] });
    } else if (numbered) {
      if (last?.kind === 'ol') last.items.push(numbered[2]);
      else blocks.push({ kind: 'ol', start: Number(numbered[1]), items: [numbered[2]] });
    } else if (!raw.trim()) {
      if (last?.kind === 'p' && last.lines.length) blocks.push({ kind: 'p', lines: [] });
    } else {
      // A heading line ("## Next steps") is shown as a bold line; no other markup is read.
      const heading = HEADING.exec(raw);
      const line = heading ? `**${heading[1].replace(/\*\*/g, '')}**` : raw;
      if (last?.kind === 'p') last.lines.push(line);
      else blocks.push({ kind: 'p', lines: [line] });
    }
  }
  return blocks.filter((block) => block.kind !== 'p' || block.lines.length > 0);
}

/** `**bold**` becomes bold; everything else stays text, with http(s) addresses as links. */
function Inline({ text }: { text: string }) {
  const parts: ReactNode[] = [];
  text.split(/\*\*([^*\n]+?)\*\*/g).forEach((part, index) => {
    if (!part) return;
    parts.push(
      index % 2 === 1 ? (
        <strong key={index}>
          <Linkified text={part} compact />
        </strong>
      ) : (
        <Linkified key={index} text={part} compact />
      ),
    );
  });
  return <>{parts}</>;
}

/**
 * A chat reply laid out like other chat apps: paragraphs, "- " bullet lists, "1. " numbered lists and
 * **bold** (C-70). Nothing is read as HTML; React escapes the text as usual.
 */
export function ChatText({ text }: { text: string }) {
  return (
    <div className="chat-text">
      {chatBlocks(text).map((block, index) =>
        block.kind === 'p' ? (
          <p key={index}>
            {block.lines.map((line, n) => (
              <span key={n}>
                {n > 0 && <br />}
                <Inline text={line} />
              </span>
            ))}
          </p>
        ) : block.kind === 'ul' ? (
          <ul key={index}>
            {block.items.map((item, n) => (
              <li key={n}>
                <Inline text={item} />
              </li>
            ))}
          </ul>
        ) : (
          <ol key={index} start={block.start === 1 ? undefined : block.start}>
            {block.items.map((item, n) => (
              <li key={n}>
                <Inline text={item} />
              </li>
            ))}
          </ol>
        ),
      )}
    </div>
  );
}
