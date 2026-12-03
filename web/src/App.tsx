import { useEffect, useState, type CSSProperties, type FormEvent } from 'react';
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router';
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  BookOpen,
  CalendarDays,
  CheckCheck,
  ChevronDown,
  LogOut,
  Mail,
  MessageCircle,
  Search,
  Settings2,
} from 'lucide-react';
import { AppProvider, useApp } from './AppContext';
import { ClubMark } from './components/ClubMark';
import { clubs } from './api/fixtures';
import { roleLabels, roles } from './api/types';
import Events from './pages/Events';
import NewEvent from './pages/NewEvent';
import EventDetail from './pages/EventDetail';
import Chat from './pages/Chat';
import Review from './pages/Review';
import Calendar from './pages/Calendar';
import Knowledge, { KnowledgeFact } from './pages/Knowledge';
import Handover from './pages/Handover';
import HandoverInterviewPage from './pages/HandoverInterview';
import Settings from './pages/Settings';
import Setup from './pages/Setup';
import Inbox from './pages/Inbox';
import Login from './pages/Login';
import Privacy from './pages/Privacy';
import { storage } from './api';
import { animateChange, PageHeading } from './components/ui';
import Turnover from './pages/Turnover';
import './theme/topbar.css';

const navigation = [
  { to: '/chat', label: 'Chat', icon: MessageCircle },
  { to: '/events', label: 'Events', icon: CalendarDays },
  { to: '/review', label: 'Review', icon: CheckCheck },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays },
  { to: '/inbox', label: 'Inbox', icon: Mail },
  { to: '/knowledge', label: 'Knowledge', icon: BookOpen },
  { to: '/settings', label: 'Settings', icon: Settings2 },
];

function BottomDock({
  items,
  pathname,
  reviewCount,
  overdueCount,
}: {
  items: typeof navigation;
  pathname: string;
  reviewCount: number;
  overdueCount: number;
}) {
  const navigate = useNavigate();
  const activeIndex = items.findIndex(({ to }) => pathname === to || pathname.startsWith(to + '/'));
  return (
    <nav
      className="bottom-dock"
      aria-label="Main navigation"
      style={
        { '--nav-count': items.length, '--nav-active': Math.max(activeIndex, 0) } as CSSProperties
      }
    >
      {activeIndex >= 0 && <span className="dock-highlight" aria-hidden="true" />}
      {items.map(({ to, label, icon: Icon }) => {
        const count = to === '/review' ? reviewCount : to === '/events' ? overdueCount : 0;
        return (
          <NavLink
            key={to}
            to={to}
            className="dock-link"
            onClick={(event) => {
              if (
                event.button !== 0 ||
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.altKey ||
                pathname === to
              )
                return;
              event.preventDefault();
              animateChange(() => navigate(to));
            }}
          >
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
  );
}

function Shell() {
  const { me, api, switchDemo, signOut, signingOut, signedOut, offline, isPresident } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const inInterview = location.pathname.startsWith('/handover/interview/');
  const [searchOpen, setSearchOpen] = useState(false);
  const title =
    navigation.find((n) => location.pathname.startsWith(n.to))?.label ??
    (location.pathname === '/handover'
      ? 'Role reference'
      : location.pathname.startsWith('/handover/interview/')
        ? 'Handover interview'
        : 'Workspace');
  useEffect(() => {
    document.title = `${title} · ClubOps`;
  }, [title]);
  if (signedOut) return <Navigate to="/login" replace />;
  if (
    !me.club.setup_complete &&
    isPresident &&
    location.pathname === '/events' &&
    storage.getItem(`clubops.setup.paused.${me.club.id}`) !== 'yes'
  )
    return <Navigate to="/setup" replace />;
  const search = (event: FormEvent) => {
    event.preventDefault();
    if (query.trim()) {
      navigate(`/knowledge?q=${encodeURIComponent(query.trim())}`);
      setSearchOpen(false);
    }
  };
  return (
    <div
      className={`app-shell app-shell--dock${location.pathname === '/chat' ? ' app-shell--chat' : ''}${inInterview ? ' app-shell--interview' : ''}`}
    >
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      {!inInterview && (
        <BottomDock
          items={navigation.filter((item) => item.to !== '/settings' || isPresident)}
          pathname={location.pathname}
          reviewCount={me.counts.review}
          overdueCount={me.counts.overdue_events}
        />
      )}
      <div className="app-body">
        <header className="topbar">
          <Link className="dock-brand" to="/events">
            <span className="brand-symbol" aria-hidden="true">
              c<span>{'•'}</span>
            </span>
            <span>
              clubops<span className="brand-dot">.</span>
            </span>
          </Link>
          <div className="club-selector">
            <ClubMark key={me.club.id} club={me.club} />
            <div>
              {api.mode === 'demo' ? (
                <label>
                  <span className="sr-only">Club</span>
                  <select
                    aria-label="Club"
                    value={me.club.id}
                    onChange={(e) => {
                      switchDemo({ club: e.target.value, role: me.role });
                      navigate('/events');
                    }}
                  >
                    {clubs.map((club) => (
                      <option key={club.id} value={club.id}>
                        {club.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <strong>{me.club.name}</strong>
              )}
              {api.mode === 'demo' && me.demo_term && (
                <small className="active-term-label">{me.demo_term.label}</small>
              )}
            </div>
          </div>
          <form className={`top-search${searchOpen ? ' expanded' : ''}`} onSubmit={search}>
            <button
              type="button"
              aria-label="Open Knowledge search"
              onClick={() => setSearchOpen(!searchOpen)}
            >
              <Search size={18} />
            </button>
            <input
              aria-label="Search Knowledge"
              placeholder="Search your club's knowledge"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </form>
          <div className="topbar-actions">
            <details className="popover">
              <summary aria-label={`${me.counts.reminders} reminders due`} className="icon-button">
                <Bell size={20} />
                {me.counts.reminders > 0 && <span className="notification-dot" />}
              </summary>
              <div className="popover-panel">
                <strong>{me.counts.reminders} reminders due</strong>
                <p>Keep the next deadline in sight.</p>
                <Link to="/calendar">
                  Open Calendar <ArrowUpRight size={14} />
                </Link>
              </div>
            </details>
            <span className="topbar-divider" />
            <details className="popover user-menu">
              <summary>
                <span className="sr-only">Your account: </span>
                <span className="avatar" aria-hidden="true">
                  {me.user.name
                    .split(' ')
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join('')}
                </span>
                <span className="user-name">
                  {me.user.name}
                  <small>{me.role_name ?? roleLabels[me.role]}</small>
                </span>
                <ChevronDown size={14} />
              </summary>
              <div className="popover-panel">
                <strong>{me.user.name}</strong>
                <p>
                  {me.role_name ?? roleLabels[me.role]} · {me.club.name}
                </p>
                <Link to="/settings">{isPresident ? 'Settings' : 'View club settings'}</Link>
                {api.mode === 'demo' && (
                  <label className="field">
                    <span>Preview as</span>
                    <select
                      aria-label="Preview role"
                      value={me.role}
                      onChange={(e) => {
                        switchDemo({ club: me.club.id, role: e.target.value as typeof me.role });
                        navigate('/events');
                      }}
                    >
                      {roles.map((role) => (
                        <option key={role} value={role}>
                          {roleLabels[role]}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                <button className="text-button" onClick={signOut} disabled={signingOut}>
                  <LogOut size={15} /> {signingOut ? 'Signing out…' : 'Sign out'}
                </button>
              </div>
            </details>
          </div>
        </header>
        {offline && (
          <div role="alert" className="connection-banner">
            Can't reach ClubOps. Your edits are kept on this page.
          </div>
        )}
        {api.mode === 'demo' && (
          <div className="demo-strip">
            <span>DEMO WORKSPACE</span> Sample club data · nothing is sent to OSA, Google or a
            sponsor.
          </div>
        )}
        {me.role === 'adviser' && (
          <section className="read-only-strip" aria-label="Adviser access">
            Adviser view · browse your club's workspace with read-only access.
          </section>
        )}
        <main
          id="main"
          className="page"
          key={`${api.mode}:${me.club.id}:${me.user.member_id}:${me.role}`}
        >
          <div className="route-enter" key={location.pathname}>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

function NotFound() {
  return (
    <>
      <PageHeading
        title="Page not found"
        description="It may have moved, or the link may be incomplete."
      />
      <Link to="/events" className="button primary">
        Back to Events <ArrowRight size={16} />
      </Link>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter useTransitions={false}>
      <AppProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route element={<Shell />}>
            <Route index element={<Navigate to="/events" replace />} />
            <Route path="events" element={<Events />} />
            <Route path="events/new" element={<NewEvent />} />
            <Route path="events/:id" element={<EventDetail />} />
            <Route path="chat" element={<Chat />} />
            <Route path="review" element={<Review />} />
            <Route path="calendar" element={<Calendar />} />
            <Route path="inbox" element={<Inbox />} />
            <Route path="knowledge" element={<Knowledge />} />
            <Route path="knowledge/:id" element={<KnowledgeFact />} />
            <Route path="handover" element={<Handover />} />
            <Route path="handover/interview/:role" element={<HandoverInterviewPage />} />
            <Route path="settings" element={<Settings />} />
            <Route path="settings/turnover" element={<Turnover />} />
            <Route path="setup" element={<Setup />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AppProvider>
    </BrowserRouter>
  );
}
