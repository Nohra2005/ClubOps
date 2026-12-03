import type { ReactNode } from 'react';

const URL_PATTERN = /(https?:\/\/[^\s<>"')\]]+)/g;

/** Plain text in which every http(s) address is a link that opens in a new tab. Nothing else is interpreted. */
export function Linkified({ text, compact = false }: { text: string; compact?: boolean }) {
  const parts: ReactNode[] = [];
  text.split(URL_PATTERN).forEach((part, index) => {
    if (index % 2 === 1) {
      const trimmed = part.replace(/[.,;:!?]+$/, '');
      let destination: URL;
      try {
        destination = new URL(trimmed);
        if (
          !['http:', 'https:'].includes(destination.protocol) ||
          destination.username ||
          destination.password
        )
          throw new Error('Unsupported link');
      } catch {
        parts.push(part);
        return;
      }
      const label = compact
        ? destination.hostname.replace(/^www\./, '') +
          (destination.pathname !== '/' || destination.search || destination.hash ? '/\u2026' : '')
        : trimmed;
      parts.push(
        <a
          key={index}
          href={trimmed}
          title={compact ? trimmed : undefined}
          target="_blank"
          rel="noopener noreferrer"
        >
          {label}
        </a>,
      );
      if (trimmed.length < part.length) parts.push(part.slice(trimmed.length));
    } else if (part) {
      parts.push(part);
    }
  });
  return <>{parts}</>;
}
