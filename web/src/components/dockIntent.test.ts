import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createDockIntent, DOCK_TIMING, type DockOpen, type DockPointer } from './dockIntent';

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

  it('the Menu button on a hover-opened dock keeps it rather than closing it', () => {
    const { intent, changes } = setup();
    intent.move(edge);
    rest();
    intent.toggle();
    expect(changes).toEqual(['hover', 'pinned']);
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
