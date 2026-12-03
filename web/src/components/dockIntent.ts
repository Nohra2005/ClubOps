/** Decides when the hidden bottom navigation opens and closes (C-60). No DOM here, so the timing
 * rules can be tested directly. Keyboard focus inside the dock is handled by the component and CSS:
 * it shows the dock whatever this says. */

/** 'hover' follows the mouse and leaves with it; 'pinned' was asked for with the Menu button. */
export type DockOpen = 'closed' | 'hover' | 'pinned';

export const DOCK_TIMING = {
  /** The mouse must rest in the bottom edge this long. */
  dwell: 250,
  /** Grace period after leaving, so crossing a gap or overshooting does not flicker. */
  hide: 450,
  /** No reveal right after the page scrolled (wheel, trackpad, middle-button autoscroll). */
  afterScroll: 500,
  /** No reveal while someone is typing. */
  afterTyping: 1200,
};
/** Height of the strip at the bottom of the window that counts as "the edge". */
export const EDGE = 6;
/** The mouse must go this far up before a dismissed dock can be opened by the edge again. */
const REARM = 24;
/** Extra room around the open dock that still counts as being on it. */
const SLACK = 16;

export type DockPointer = {
  x: number;
  y: number;
  /** Mouse buttons currently held; non-zero means a drag or selection. */
  buttons: number;
  viewportHeight: number;
  /** Where the dock sits when it is shown, in window coordinates. */
  dock: { left: number; right: number; top: number };
};

export function createDockIntent(
  onChange: (open: DockOpen) => void,
  /** Something else owns the screen (a dialog), so the edge must stay quiet. */
  blocked: () => boolean = () => false,
) {
  let open: DockOpen = 'closed';
  let armed = true;
  let quietUntil = 0;
  let dwell: ReturnType<typeof setTimeout> | undefined;
  let hide: ReturnType<typeof setTimeout> | undefined;

  const cancelDwell = () => {
    clearTimeout(dwell);
    dwell = undefined;
  };
  const cancelHide = () => {
    clearTimeout(hide);
    hide = undefined;
  };
  const set = (next: DockOpen) => {
    cancelDwell();
    cancelHide();
    if (next === open) return;
    open = next;
    onChange(next);
  };
  const hideLater = () => {
    // Not restarted by further movement: the dock leaves a fixed time after the mouse does.
    hide ??= setTimeout(() => set('closed'), DOCK_TIMING.hide);
  };
  const quiet = (ms: number) => {
    cancelDwell();
    quietUntil = Math.max(quietUntil, Date.now() + ms);
  };
  const dismiss = () => {
    armed = false;
    set('closed');
  };

  return {
    move({ x, y, buttons, viewportHeight, dock }: DockPointer) {
      if (open === 'pinned') return;
      if (open === 'hover') {
        if (y >= dock.top - SLACK && x >= dock.left - SLACK && x <= dock.right + SLACK)
          cancelHide();
        else hideLater();
        return;
      }
      if (y < viewportHeight - REARM) armed = true;
      const atEdge = y >= viewportHeight - EDGE && x >= dock.left && x <= dock.right;
      if (!atEdge || buttons !== 0 || !armed || Date.now() < quietUntil || blocked()) {
        cancelDwell();
        return;
      }
      dwell ??= setTimeout(() => {
        dwell = undefined;
        if (!blocked()) set('hover');
      }, DOCK_TIMING.dwell);
    },
    leaveWindow() {
      cancelDwell();
      if (open === 'hover') hideLater();
    },
    /** A mouse button or finger went down. Pressing anywhere else closes the dock. */
    press(insideDock: boolean) {
      cancelDwell();
      if (!insideDock) dismiss();
    },
    scrolled() {
      quiet(DOCK_TIMING.afterScroll);
    },
    typed() {
      quiet(DOCK_TIMING.afterTyping);
      set('closed');
    },
    /** The Menu button. On a dock the mouse already opened, it keeps it open instead. */
    toggle() {
      if (open === 'pinned') dismiss();
      else set('pinned');
    },
    /** A dock link was used. A mouse user is still on the dock, so it leaves when they do. */
    activated(byMouse: boolean) {
      if (byMouse) set('hover');
      else dismiss();
    },
    dismiss,
    current: () => open,
    dispose() {
      cancelDwell();
      cancelHide();
    },
  };
}
