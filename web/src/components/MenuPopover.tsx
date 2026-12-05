import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router';
import { usePopupDismiss, type ClosePopup } from './usePopupDismiss';

/** A summary that opens a floating panel; it closes on mouse leave, outside click, Escape and navigation. */
export function MenuPopover({
  className,
  summary,
  children,
}: {
  className?: string;
  summary: ReactNode;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  const [open, setOpen] = useState(false);
  const { key } = useLocation();
  const close = useCallback<ClosePopup>(({ restoreFocus }) => {
    const details = ref.current;
    if (!details?.open) return;
    setOpen(false);
    if (restoreFocus) details.querySelector('summary')?.focus();
  }, []);
  useEffect(() => close({ restoreFocus: false }), [key, close]);
  usePopupDismiss(ref, open, close);
  return (
    <details ref={ref} className={`popover${className ? ` ${className}` : ''}`} open={open}>
      <summary
        onClick={(event) => {
          event.preventDefault();
          setOpen((previous) => !previous);
        }}
      >
        {summary}
      </summary>
      {children}
    </details>
  );
}
