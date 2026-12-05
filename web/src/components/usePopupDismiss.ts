import { useLayoutEffect, type RefObject } from 'react';

/** How long the mouse may be outside an open menu (crossing a gap, overshooting) before it closes. */
export const LEAVE_GRACE_MS = 300;

export type ClosePopup = (options: { restoreFocus: boolean }) => void;

/**
 * Closes an open floating menu the way people expect (C-80): when the mouse leaves it,
 * on a click or tap outside, on Escape (focus returns to the trigger) and when keyboard focus
 * moves out of it.
 */
export function usePopupDismiss(
  root: RefObject<HTMLElement | null>,
  open: boolean,
  close: ClosePopup,
) {
  useLayoutEffect(() => {
    const node = root.current;
    if (!open || !node) return;
    let timer: number | undefined;
    const cancel = () => {
      window.clearTimeout(timer);
      timer = undefined;
    };
    const onLeave = (event: PointerEvent) => {
      // Touch and pen have no hover: a tap outside closes instead.
      if (event.pointerType !== 'mouse') return;
      // A native select list opens outside the page; keep the menu while it is in use.
      const active = document.activeElement;
      if (active instanceof HTMLSelectElement && node.contains(active)) return;
      cancel();
      timer = window.setTimeout(() => close({ restoreFocus: false }), LEAVE_GRACE_MS);
    };
    const onPointerDown = (event: PointerEvent) => {
      if (!node.contains(event.target as Node)) close({ restoreFocus: false });
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      close({ restoreFocus: true });
    };
    const onFocusOut = (event: FocusEvent) => {
      const next = event.relatedTarget as Node | null;
      if (next && !node.contains(next)) close({ restoreFocus: false });
    };
    node.addEventListener('pointerleave', onLeave);
    node.addEventListener('pointerenter', cancel);
    node.addEventListener('focusout', onFocusOut);
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      cancel();
      node.removeEventListener('pointerleave', onLeave);
      node.removeEventListener('pointerenter', cancel);
      node.removeEventListener('focusout', onFocusOut);
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [root, open, close]);
}
