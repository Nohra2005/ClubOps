import { useEffect, useRef, useState, type FormEvent } from 'react';
import {
  BrowserRouter,
  Link,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router';
import {
  ArrowRight,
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
import { BottomDock } from './components/BottomDock';
import { ClubMark } from './components/ClubMark';
import { HandoverNotice } from './components/HandoverNotice';
import { MenuPopover } from './components/MenuPopover';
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
import AcceptInvite from './pages/AcceptInvite';
import { storage } from './api';
import { PageHeading } from './components/ui';
import Turnover from './pages/Turnover';
import AdminApp from './admin/AdminApp';
import './theme/topbar.css';
import { OsaAppBridge } from './osa/bridge';

const navigation = [
  { to: '/chat', label: 'Chat', icon: MessageCircle },
  { to: '/events', label: 'Events', icon: CalendarDays },
  { to: '/review', label: 'Review', icon: CheckCheck },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays },
  { to: '/inbox', label: 'Inbox', icon: Mail },
  { to: '/knowledge', label: 'Knowledge', icon: BookOpen },
  { to: '/settings', label: 'Settings', icon: Settings2 },
];

function Shell() {
  const { me, api, switchDemo, signOut, signingOut, signedOut, offline, isPresident, hasFeature } =
    useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const inInterview = location.pathname.startsWith('/handover/interview/');
  const [searchOpen, setSearchOpen] = useState(false);
  const searchInput = useRef<HTMLInputElement>(null);
  const searchTrigger = useRef<HTMLButtonElement>(null);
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
  useEffect(() => {
    if (searchOpen) searchInput.current?.focus();
  }, [searchOpen]);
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
          items={navigation.filter(
            (item) =>
              (item.to !== '/settings' || isPresident) &&
              (item.to !== '/inbox' || hasFeature('inbox')),
          )}
          pathname={location.pathname}
          reviewCount={me.counts.review}
          overdueCount={me.counts.overdue_events}
        />
      )}
      <OsaAppBridge />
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
          <form
            className={`top-search${searchOpen ? ' expanded' : ''}`}
            role="search"
            aria-label="Club knowledge"
            onSubmit={search}
            onKeyDown={(event) => {
              if (event.key === 'Escape' && searchOpen) {
                event.stopPropagation();
                setSearchOpen(false);
                requestAnimationFrame(() => searchTrigger.current?.focus());
              }
            }}
          >
            <button
              ref={searchTrigger}
              className="top-search-trigger"
              type="button"
              aria-label="Open Knowledge search"
              aria-expanded={searchOpen}
              aria-controls="top-search-input"
              onClick={() => setSearchOpen(true)}
            >
              <Search size={18} aria-hidden="true" />
            </button>
            <input
              ref={searchInput}
              id="top-search-input"
              aria-label="Search Knowledge"
              placeholder="Search Knowledge"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button
              className="top-search-submit"
              type="submit"
              aria-label="Submit Knowledge search"
            >
              <Search size={18} aria-hidden="true" />
            </button>
          </form>
          <div className="topbar-actions">
            <span className="topbar-divider" />
            <MenuPopover
              className="user-menu"
              summary={
                <>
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
                </>
              }
            >
              <div className="popover-panel">
                <strong>{me.user.name}</strong>
                <p>
                  {me.role_name ?? roleLabels[me.role]} · {me.club.name}
                </p>
                <Link
                  to="/settings"
                  onClick={(event) =>
                    event.currentTarget.closest('details')?.removeAttribute('open')
                  }
                >
                  {isPresident ? 'Settings' : 'View club settings'}
                </Link>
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
                <button className="button" onClick={signOut} disabled={signingOut}>
                  <LogOut size={15} /> {signingOut ? 'Signing out…' : 'Sign out'}
                </button>
              </div>
            </MenuPopover>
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
        <HandoverNotice />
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
      <Routes>
        <Route path="/accept-invite" element={<AcceptInvite />} />
        <Route
          element={
            <AppProvider>
              <Outlet />
            </AppProvider>
          }
        >
          <Route path="/login" element={<Login />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/admin/*" element={<AdminApp />} />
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
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
