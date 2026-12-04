import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { createApi, getDemoSession, setDemoSession } from './api';
import type { ApiClient } from './api/client';
import type { DemoSession } from './api/mock';
import type { ClubFeature, Me } from './api/types';
import { useResource } from './hooks';

interface Context {
  api: ApiClient;
  me: Me;
  canEdit: boolean;
  hasFeature: (feature: ClubFeature) => boolean;
  isPresident: boolean;
  refresh: () => void;
  notify: (text: string) => void;
  switchDemo: (session: DemoSession) => void;
  offline: boolean;
  signedOut: boolean;
  signOut: () => Promise<void>;
  signingOut: boolean;
  signIn: () => void;
}
/* The .toast animation in styles.css fades out over this same time. */
const TOAST_MS = 4500;
const AppContext = createContext<Context | null>(null);
export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) throw new Error('App context is missing');
  return context;
};

export function AppProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState(getDemoSession);
  const api = useMemo(() => createApi(session), [session]);
  // /admin has its own provider and no club: never ask /api/me from here (it redirects an admin to /admin).
  const adminPath = window.location.pathname.startsWith('/admin');
  const user = useResource(
    () => (adminPath ? new Promise<Me>(() => {}) : api.me()),
    [api, adminPath],
    true,
  );
  const [toast, setToast] = useState('');
  const [offline, setOffline] = useState(false);
  const [signedOut, setSignedOut] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const signOutLock = useRef(false);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(''), TOAST_MS);
    return () => clearTimeout(timer);
  }, [toast]);
  useEffect(() => {
    const down = () => setOffline(true);
    const up = () => setOffline(false);
    const storage = () =>
      setToast('Browser storage is unavailable. Changes stay in this tab only.');
    window.addEventListener('clubops-offline', down);
    window.addEventListener('offline', down);
    window.addEventListener('online', up);
    window.addEventListener('clubops-reachable', up);
    window.addEventListener('clubops-storage-unavailable', storage);
    const ended = () => {
      if (window.location.pathname !== '/login') window.location.assign('/login');
    };
    window.addEventListener('clubops-signed-out', ended);
    return () => {
      window.removeEventListener('clubops-signed-out', ended);
      window.removeEventListener('clubops-offline', down);
      window.removeEventListener('offline', down);
      window.removeEventListener('online', up);
      window.removeEventListener('clubops-reachable', up);
      window.removeEventListener('clubops-storage-unavailable', storage);
    };
  }, []);
  // /login is public; /admin has its own provider (J-38: the admin session has no club).
  if (window.location.pathname === '/login' || adminPath) return <>{children}</>;
  if (
    user.loading &&
    (!user.value ||
      (api.mode === 'demo' &&
        (user.value.club.id !== session.club || user.value.role !== session.role)))
  )
    return (
      <div className="boot">
        <div className="brand-symbol">
          c<span>•</span>
        </div>
        <p>Opening your club workspace…</p>
        <div className="skeleton" />
      </div>
    );
  if (user.error || !user.value)
    return (
      <div className="boot">
        <h1>Let's get you connected.</h1>
        <p role={user.error ? 'alert' : undefined}>{user.error}</p>
        <button className="button primary" onClick={user.reload}>
          Try again
        </button>
        <a className="button" href="/login">
          Sign in
        </a>
      </div>
    );
  const me = user.value;
  return (
    <AppContext
      value={{
        api,
        me,
        canEdit: me.role !== 'adviser',
        hasFeature: (feature) => me.role !== 'adviser' && (me.features?.includes(feature) ?? true),
        isPresident: me.role === 'president',
        refresh: user.reload,
        notify: setToast,
        switchDemo: (next) => {
          setDemoSession(next);
          setSession(next);
          setOffline(false);
        },
        offline,
        signedOut,
        signingOut,
        signOut: async () => {
          if (signOutLock.current) return;
          if (api.mode === 'demo') {
            setSignedOut(true);
            return;
          }
          signOutLock.current = true;
          setSigningOut(true);
          try {
            await api.logout();
            setSignedOut(true);
            window.location.assign('/login');
          } catch (cause) {
            setToast(
              cause instanceof Error
                ? cause.message
                : 'Sign-out could not finish. Please try again.',
            );
          } finally {
            signOutLock.current = false;
            setSigningOut(false);
          }
        },
        signIn: () => setSignedOut(false),
      }}
    >
      {children}
      {toast && (
        <div className="toast" role="status" key={toast}>
          {toast}
          <button aria-label="Dismiss notification" onClick={() => setToast('')}>
            ×
          </button>
        </div>
      )}
    </AppContext>
  );
}
