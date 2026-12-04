import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router';
import { Activity, Building2, Inbox, LayoutDashboard, LogOut, ShieldCheck } from 'lucide-react';
import { createApi } from '../api';
import { ApiError, type ApiClient } from '../api/client';
import { BottomDock } from '../components/BottomDock';
import { MenuPopover } from '../components/MenuPopover';
import { useResource } from '../hooks';
import type { AdminMe } from './model';
import AdminOverview from './Overview';
import AdminRequests from './Requests';
import AdminClubs from './Clubs';
import AdminClubDetail from './ClubDetail';
import AdminPlatform from './Platform';
import AdminActivity from './Activity';
import '../theme/topbar.css';
import './admin.css';

interface AdminContext {
  api: ApiClient;
  me: AdminMe;
  notify: (text: string) => void;
}
const Context = createContext<AdminContext | null>(null);
export const useAdmin = () => {
  const found = useContext(Context);
  if (!found) throw new Error('Admin context is missing');
  return found;
};

const MEMBER = 'member' as const;

const navigation = [
  { to: '/admin/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/admin/requests', label: 'Requests', icon: ShieldCheck },
  { to: '/admin/clubs', label: 'Clubs', icon: Building2 },
  { to: '/admin/platform', label: 'Platform', icon: Inbox },
  { to: '/admin/activity', label: 'Activity', icon: Activity },
];

/** J-38: the platform admin's own app. It shares the theme, dock and components with the club workspace, but has
 * no club: it never calls `/api/me` for club data, and a member who opens it is sent back to their club. */
export default function AdminApp() {
  const api = useMemo(() => createApi(), []);
  // A signed-in club member is refused here (403): their home is their club's workspace.
  const me = useResource(
    () =>
      api.adminMe().catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 403) return MEMBER;
        throw error;
      }),
    [api],
  );
  const [toast, setToast] = useState('');
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(''), 4500);
    return () => clearTimeout(timer);
  }, [toast]);
  useEffect(() => {
    const ended = () => window.location.assign('/login');
    window.addEventListener('clubops-signed-out', ended);
    return () => window.removeEventListener('clubops-signed-out', ended);
  }, []);
  if (api.mode !== 'http')
    return (
      <div className="boot">
        <h1>Admin dashboard</h1>
        <p>The admin dashboard works with the live ClubOps server only. It has no demo data.</p>
        <a className="button primary" href="/events">
          Back to the demo workspace
        </a>
      </div>
    );
  if (me.loading)
    return (
      <div className="boot">
        <div className="brand-symbol">
          c<span>•</span>
        </div>
        <p>Opening the admin dashboard…</p>
        <div className="skeleton" />
      </div>
    );
  if (me.value === MEMBER) return <LeaveForClub />;
  if (!me.value) {
    return (
      <div className="boot">
        <h1>Let's get you connected.</h1>
        <p role="alert">{me.error}</p>
        <button className="button primary" onClick={me.reload}>
          Try again
        </button>
        <a className="button" href="/login">
          Sign in
        </a>
      </div>
    );
  }
  return (
    <Context value={{ api, me: me.value, notify: setToast }}>
      <Routes>
        <Route element={<AdminShell />}>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<AdminOverview />} />
          <Route path="requests" element={<AdminRequests />} />
          <Route path="clubs" element={<AdminClubs />} />
          <Route path="clubs/:id" element={<AdminClubDetail />} />
          <Route path="platform" element={<AdminPlatform />} />
          <Route path="activity" element={<AdminActivity />} />
          <Route path="*" element={<Navigate to="overview" replace />} />
        </Route>
      </Routes>
      {toast && (
        <div className="toast" role="status">
          {toast}
          <button aria-label="Dismiss notification" onClick={() => setToast('')}>
            ×
          </button>
        </div>
      )}
    </Context>
  );
}

function AdminShell() {
  const { api, me, notify } = useAdmin();
  const location = useLocation();
  const [signingOut, setSigningOut] = useState(false);
  const title = navigation.find((n) => location.pathname.startsWith(n.to))?.label ?? 'Admin';
  useEffect(() => {
    document.title = `${title} · ClubOps Admin`;
  }, [title]);
  async function signOut() {
    setSigningOut(true);
    try {
      await api.logout();
      window.location.assign('/login');
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : 'Sign-out could not finish. Try again.');
      setSigningOut(false);
    }
  }
  return (
    <div className="app-shell app-shell--dock admin-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <BottomDock
        items={navigation}
        pathname={location.pathname}
        reviewCount={0}
        overdueCount={0}
      />
      <div className="app-body">
        <header className="topbar">
          <Link className="dock-brand" to="/admin/overview">
            <span className="brand-symbol" aria-hidden="true">
              c<span>{'•'}</span>
            </span>
            <span>
              clubops<span className="brand-dot">.</span>
            </span>
          </Link>
          <div className="club-selector">
            <span className="club-mark admin-mark" aria-hidden="true">
              <ShieldCheck size={18} />
            </span>
            <div>
              <strong>ClubOps Admin</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <span className="topbar-divider" />
            <MenuPopover
              className="user-menu"
              summary={
                <>
                  <span className="sr-only">Your account: </span>
                  <span className="avatar" aria-hidden="true">
                    {me.user.email.slice(0, 2).toUpperCase()}
                  </span>
                  <span className="user-name">
                    {me.user.email}
                    <small>Admin</small>
                  </span>
                </>
              }
            >
              <div className="popover-panel">
                <strong>{me.user.email}</strong>
                <p>ClubOps admin · manages every club</p>
                <button className="button" onClick={signOut} disabled={signingOut}>
                  <LogOut size={15} /> {signingOut ? 'Signing out…' : 'Sign out'}
                </button>
              </div>
            </MenuPopover>
          </div>
        </header>
        <main id="main" className="page">
          <div className="route-enter" key={location.pathname}>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

export function Stat({ label, value, to }: { label: string; value: number; to: string }) {
  return (
    <Link className="admin-stat panel" to={to}>
      <span>{label}</span>
      <strong>{value}</strong>
    </Link>
  );
}

export function Reason({
  value,
  onChange,
  label,
  hint,
}: {
  value: string;
  onChange: (text: string) => void;
  label: string;
  hint: string;
}): ReactNode {
  return (
    <label className="field">
      <span>{label}</span>
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        maxLength={500}
        rows={3}
        required
      />
      <small>{hint}</small>
    </label>
  );
}

/** A member's workspace runs under the club provider, which is set up on page load; a client-side redirect would
 * render it without one, so leave /admin with a full load. */
function LeaveForClub() {
  useEffect(() => window.location.replace('/events'), []);
  return null;
}
