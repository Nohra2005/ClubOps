import { useEffect, useState, type RefObject } from 'react';
import { createDockIntent, type DockOpen } from './dockIntent';

/** Only a real mouse or trackpad may open the dock by position. Touch uses the Menu button. */
const HOVER_DEVICE = '(hover: hover) and (pointer: fine)';
const TYPING_TARGET = 'input, textarea, select, [contenteditable]:not([contenteditable="false"])';
const MODIFIERS = ['Shift', 'Control', 'Alt', 'Meta'];
const SCROLL_KEYS = ['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '];

/** Feeds page events to the dock rules. Listens only: nothing invisible is laid over the page. */
export function useDockReveal(
  nav: RefObject<HTMLElement | null>,
  toggle: RefObject<HTMLButtonElement | null>,
) {
  const [open, setOpen] = useState<DockOpen>('closed');
  const [intent] = useState(() =>
    createDockIntent(setOpen, () => document.querySelector('dialog[open]') !== null),
  );

  useEffect(() => {
    const inDock = (target: EventTarget | null) =>
      target instanceof Node &&
      Boolean(nav.current?.contains(target) || toggle.current?.contains(target));
    const move = (event: PointerEvent) => {
      const dock = nav.current;
      if (!dock || event.pointerType !== 'mouse' || !window.matchMedia(HOVER_DEVICE).matches)
        return;
      const origin = dock.offsetParent?.getBoundingClientRect();
      const left = (origin?.left ?? 0) + dock.offsetLeft;
      const top = (origin?.top ?? 0) + dock.offsetTop;
      const handle = toggle.current?.getBoundingClientRect();
      // Layout offsets ignore the slide transform, so this is where the dock sits when shown.
      intent.move({
        x: event.clientX,
        y: event.clientY,
        buttons: event.buttons,
        viewportHeight: document.documentElement.clientHeight,
        dock: {
          left,
          right: left + dock.offsetWidth,
          top,
        },
        handle,
      });
    };
    const out = (event: PointerEvent) => {
      if (event.pointerType === 'mouse' && !event.relatedTarget) intent.leaveWindow();
    };
    const down = (event: PointerEvent) => intent.press(inDock(event.target));
    const scrolled = (event: Event) => {
      // Nested lists can scroll themselves during an update. The island's fixed target has not
      // moved, so that must not cancel deliberate hover. Wheel/key/drag activity is tracked separately.
      if (
        event.target === document ||
        event.target === document.documentElement ||
        event.target === document.body
      )
        intent.scrolled();
    };
    const wheel = () => intent.scrolled(true);
    const blur = () => intent.leaveWindow();
    const resize = () => intent.dismiss();
    const focus = (event: FocusEvent) => {
      if (intent.current() === 'pinned' && !inDock(event.target)) intent.dismiss();
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        // Leaving a focused link would otherwise keep the dock up.
        if (nav.current?.contains(document.activeElement)) toggle.current?.focus();
        intent.dismiss();
      } else if (event.target instanceof Element && event.target.closest(TYPING_TARGET)) {
        if (!MODIFIERS.includes(event.key)) intent.typed();
      } else if (event.key === 'Tab' && intent.current() === 'hover') {
        // Focus is about to move: do not leave a mouse-opened dock over it.
        intent.dismiss();
      } else if (SCROLL_KEYS.includes(event.key) && !inDock(event.target)) {
        intent.scrolled(true);
      }
    };
    const passive = { capture: true, passive: true };
    document.addEventListener('pointermove', move, passive);
    document.addEventListener('pointerout', out, passive);
    document.addEventListener('pointerdown', down, passive);
    document.addEventListener('wheel', wheel, passive);
    document.addEventListener('scroll', scrolled, passive);
    document.addEventListener('focusin', focus, true);
    document.addEventListener('keydown', key, true);
    window.addEventListener('blur', blur);
    window.addEventListener('resize', resize);
    return () => {
      intent.dispose();
      document.removeEventListener('pointermove', move, true);
      document.removeEventListener('pointerout', out, true);
      document.removeEventListener('pointerdown', down, true);
      document.removeEventListener('wheel', wheel, true);
      document.removeEventListener('scroll', scrolled, true);
      document.removeEventListener('focusin', focus, true);
      document.removeEventListener('keydown', key, true);
      window.removeEventListener('blur', blur);
      window.removeEventListener('resize', resize);
    };
  }, [intent, nav, toggle]);

  return { open, intent };
}
