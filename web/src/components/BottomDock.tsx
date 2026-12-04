import { useEffect, useRef, useState, type CSSProperties, type MouseEvent } from 'react';
import { NavLink, useNavigate } from 'react-router';
import { ChevronUp, GripHorizontal, type LucideIcon } from 'lucide-react';
import { animateChange } from './ui';
import { useDockReveal } from './useDockReveal';
import '../theme/dock-autohide.css';

export type DockItem = { to: string; label: string; icon: LucideIcon };

/** Main navigation reveals after settled hover on its island/edge, keyboard focus, or the explicit
 * Menu fallback (C-60/C-70). The links are always in the page and in the
 * tab order; hiding only slides them below the window. */
export function BottomDock({
  items,
  pathname,
  reviewCount,
  overdueCount,
}: {
  items: DockItem[];
  pathname: string;
  reviewCount: number;
  overdueCount: number;
}) {
  const navigate = useNavigate();
  const nav = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const pointer = useRef('');
  const [keyboard, setKeyboard] = useState(false);
  const { open, intent } = useDockReveal(nav, toggle);
  const activeIndex = items.findIndex(({ to }) => pathname === to || pathname.startsWith(to + '/'));

  // Arriving on a page some other way (search, a link in the page) puts a pinned dock away.
  useEffect(() => {
    if (intent.current() === 'pinned') intent.dismiss();
  }, [intent, pathname]);

  const follow = (event: MouseEvent, to: string) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
      return;
    // detail is 0 when the keyboard activated the link.
    const mouse = event.detail > 0 && pointer.current === 'mouse';
    if (mouse) {
      // A previous keyboard selection can still own focus because mouse-down does not move it.
      const focused = document.activeElement;
      if (focused instanceof HTMLElement && nav.current?.contains(focused)) focused.blur();
      setKeyboard(false);
    }
    intent.activated(mouse);
    if (pathname === to) return;
    event.preventDefault();
    animateChange(() => navigate(to));
  };

  return (
    <div className="dock-island" data-open={open !== 'closed' || keyboard}>
      <button
        ref={toggle}
        type="button"
        className="dock-toggle"
        aria-label="Menu"
        aria-controls="main-dock"
        aria-expanded={open !== 'closed' || keyboard}
        onClick={() => intent.toggle()}
      >
        <span className="dock-touch-label">
          <ChevronUp size={14} aria-hidden="true" /> Menu
        </span>
        <span className="dock-desktop-label" aria-hidden="true">
          <GripHorizontal size={16} />
          <span>Menu</span>
          <ChevronUp size={12} />
        </span>
      </button>
      <nav
        ref={nav}
        id="main-dock"
        className="bottom-dock"
        data-open={open !== 'closed'}
        aria-label="Main navigation"
        style={
          { '--nav-count': items.length, '--nav-active': Math.max(activeIndex, 0) } as CSSProperties
        }
        onPointerDown={(event) => {
          pointer.current = event.pointerType;
        }}
        // A click must not leave focus in the dock, or a later key press would pop it up again.
        onMouseDown={(event) => event.preventDefault()}
        onFocus={(event) => setKeyboard(event.target.matches(':focus-visible'))}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setKeyboard(false);
        }}
      >
        {activeIndex >= 0 && <span className="dock-highlight" aria-hidden="true" />}
        {items.map(({ to, label, icon: Icon }) => {
          const count = to === '/review' ? reviewCount : to === '/events' ? overdueCount : 0;
          return (
            <NavLink key={to} to={to} className="dock-link" onClick={(event) => follow(event, to)}>
              <span className="dock-icon" aria-hidden="true">
                <Icon size={19} strokeWidth={1.8} />
                {count > 0 && <span className="dock-badge">{count}</span>}
              </span>
              <span className="dock-label">{label}</span>
              {count > 0 && (
                <span className="sr-only">
                  {count} {to === '/review' ? 'pending' : 'overdue'}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
