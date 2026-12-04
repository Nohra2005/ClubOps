import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createDockIntent,
  DOCK_TIMING,
  INTENT_RADIUS,
  type DockOpen,
  type DockPointer,
} from './dockIntent';

const VIEWPORT = 800;
const dock = { left: 360, right: 1080, top: 705 };
const at = (x: number, y: number, buttons = 0): DockPointer => ({
  x,
  y,
  buttons,
  viewportHeight: VIEWPORT,
  dock,
});
const edge = at(720, VIEWPORT - 2);
const onDock = at(720, 730);
const page = at(720, 300);

function setup(blocked: () => boolean = () => false) {
  const changes: DockOpen[] = [];
  return { changes, intent: createDockIntent((open) => changes.push(open), blocked) };
}
const rest = (ms = DOCK_TIMING.dwell) => vi.advanceTimersByTime(ms);

describe('hidden dock intent (F-580)', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  const handle = { left: 658, right: 782, top: 760, bottom: 792 };
  const island = (x = 720, y = 770) => ({ ...at(x, y), handle });

  it('opens from the visible island without reaching the screen edge', () => {
    const { intent, changes } = setup();
    intent.move(island());
    rest();
    expect(changes).toEqual(['hover']);
  });

  it('requires settling, not time spent sweeping across the island', () => {
    const { intent, changes } = setup();
    for (let x = handle.left + 1; x < handle.right; x += INTENT_RADIUS + 1) {
      intent.move(island(x));
      rest(40);
    }
    intent.move(page);
    rest();
    expect(changes).toEqual([]);
    intent.move(island());
    rest();
    expect(changes).toEqual(['hover']);
  });

  it('allows a little hand jitter but restarts the dwell after a larger movement', () => {
    const { intent, changes } = setup();
    intent.move(island());
    rest(100);
    intent.move(island(720 + INTENT_RADIUS - 1));
    rest(100);
    intent.move(island(720 + INTENT_RADIUS + 1));
    rest(DOCK_TIMING.dwell - 1);
    expect(changes).toEqual([]);
    rest(1);
    expect(changes).toEqual(['hover']);
  });

  it('does not rearm after Escape while the pointer is still on the upper island', () => {
    const { intent, changes } = setup();
    intent.move(island(720, 762));
    rest();
    intent.dismiss();
    intent.move(island(721, 762));
    rest(5000);
    expect(changes).toEqual(['hover', 'closed']);
    intent.move(page);
    intent.move(island());
    rest();
    expect(changes).toEqual(['hover', 'closed', 'hover']);
  });

  it('retracts hover navigation when scrolling begins, but preserves explicit touch intent', () => {
    const { intent, changes } = setup();
    intent.move(island());
    rest();
    intent.scrolled(true);
    intent.move(island());
    rest(5000);
    expect(changes).toEqual(['hover', 'closed']);
    intent.toggle();
    intent.scrolled(true);
    expect(intent.current()).toBe('pinned');
  });

  it('does not dismiss deliberate hover when content scrolls programmatically', () => {
    const { intent } = setup();
    intent.move(island());
    rest();
    intent.scrolled();
    expect(intent.current()).toBe('hover');
  });

  it('opens only after the mouse rests on the bottom edge', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest(DOCK_TIMING.dwell - 1);
    expect(changes).toEqual([]);
    rest(1);
    expect(changes).toEqual(['hover']);
  });

  it('ignores passing touches, near misses and the bottom corners', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest(DOCK_TIMING.dwell - 50);
    intent.move(page);
    rest();
    intent.move(at(720, VIEWPORT - 20));
    rest();
    intent.move(at(20, VIEWPORT - 1));
    rest();
    intent.move(edge);
    intent.leaveWindow();
    rest();
    expect(changes).toEqual([]);
  });

  it('stays quiet during drags, presses, scrolling, typing and dialogs', () => {
    let dialog = false;
    const { intent, changes } = setup(() => dialog);
    intent.move({ ...edge, buttons: 4 });
    rest();
    intent.move(edge);
    intent.press(false);
    rest();
    intent.move(edge);
    rest();
    expect(changes).toEqual([]);

    intent.move(page);
    intent.move(edge);
    intent.scrolled();
    rest();
    intent.move(edge);
    rest();
    expect(changes).toEqual([]);

    rest(DOCK_TIMING.afterScroll);
    intent.typed();
    intent.move(edge);
    rest();
    expect(changes).toEqual([]);

    rest(DOCK_TIMING.afterTyping);
    intent.move(edge);
    dialog = true;
    rest();
    intent.move(edge);
    rest();
    expect(changes).toEqual([]);
  });

  it('does not flicker while the pointer crosses the gap or briefly overshoots', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest();
    intent.move(at(720, 770)); // the gap between the edge and the dock
    intent.move(onDock);
    rest(5000);
    intent.move(page);
    rest(DOCK_TIMING.hide - 1);
    intent.move(onDock);
    rest(5000);
    expect(changes).toEqual(['hover']);
  });

  it('hides a fixed delay after the pointer leaves, even if it keeps moving', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest();
    intent.move(page);
    rest(DOCK_TIMING.hide - 100);
    intent.move(at(100, 100));
    rest(100);
    expect(changes).toEqual(['hover', 'closed']);
  });

  it('after a dismissal waits for the pointer to leave the edge before opening again', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest();
    intent.dismiss();
    intent.move(edge);
    rest(5000);
    expect(changes).toEqual(['hover', 'closed']);
    intent.move(page);
    intent.move(edge);
    rest();
    expect(changes).toEqual(['hover', 'closed', 'hover']);
  });

  it('keeps a Menu-button dock open until it is dismissed, and the button closes it', () => {
    const { intent, changes } = setup();
    intent.toggle();
    intent.move(page);
    intent.leaveWindow();
    rest(5000);
    expect(changes).toEqual(['pinned']);
    intent.toggle();
    expect(changes).toEqual(['pinned', 'closed']);
  });

  it('the Menu button retracts a hover-opened dock without immediately reopening it', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest();
    intent.toggle();
    intent.move(edge);
    rest(5000);
    expect(changes).toEqual(['hover', 'closed']);
  });

  it('after a link, keeps mouse intent and clears explicit touch or keyboard intent', () => {
    const { intent, changes } = setup();
    intent.toggle();
    intent.activated(true);
    intent.move(onDock);
    rest(5000);
    expect(changes).toEqual(['pinned', 'hover']);
    intent.activated(false);
    expect(changes).toEqual(['pinned', 'hover', 'closed']);
  });

  it('cancels pending timers when disposed', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    intent.dispose();
    rest(5000);
    expect(changes).toEqual([]);
  });
});
