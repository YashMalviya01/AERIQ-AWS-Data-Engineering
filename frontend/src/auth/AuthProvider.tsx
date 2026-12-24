import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  InMemoryWebStorage,
  User,
  UserManager,
  WebStorageStateStore,
  type UserManagerSettings,
} from 'oidc-client-ts';
import { apiClient } from '../api/client';

const ADMIN_GROUP = 'aeriq-admins';
const transactionStore = new WebStorageStateStore({
  store: window.sessionStorage,
});

function createAuthManager(): UserManager | null {
  const authority = import.meta.env.VITE_COGNITO_AUTHORITY;
  const clientId = import.meta.env.VITE_COGNITO_CLIENT_ID;
  if (!authority || !clientId) return null;

  const redirectUri =
    import.meta.env.VITE_COGNITO_REDIRECT_URI ??
    window.location.origin;
  const postLogoutRedirectUri =
    import.meta.env.VITE_COGNITO_LOGOUT_URI ??
    window.location.origin;

  const settings: UserManagerSettings = {
    authority,
    client_id: clientId,
    redirect_uri: redirectUri,
    post_logout_redirect_uri: postLogoutRedirectUri,
    response_type: 'code',
    scope: 'openid email',
    automaticSilentRenew: false,
    monitorSession: false,
    stateStore: transactionStore,
    userStore: new WebStorageStateStore({
      store: new InMemoryWebStorage(),
    }),
  };
  return new UserManager(settings);
}

const authManager = createAuthManager();

interface AuthContextValue {
  isConfigured: boolean;
  isLoading: boolean;
  error: string | null;
  user: User | null;
  accessToken: string | null;
  isAdministrator: boolean;
  signIn: () => Promise<void>;
  signOut: () => Promise<void>;
  clearSession: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const initialization = useRef<Promise<User | null> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(Boolean(authManager));

  useEffect(() => {
    apiClient.setAccessTokenProvider(() => user?.access_token ?? null);
  }, [user]);

  useEffect(() => {
    if (!authManager) {
      setIsLoading(false);
      return;
    }

    let active = true;
    const parameters = new URLSearchParams(window.location.search);
    const callback = parameters.has('code') || parameters.has('error');
    // Strict Mode replays effects. Authorization codes are single-use, so share
    // one initialization promise across those effect lifetimes.
    if (!initialization.current) {
      initialization.current = callback
        ? authManager.signinRedirectCallback()
        : authManager.getUser();
    }
    const loadUser = async () => {
      try {
        const next = await initialization.current;
        if (!active) return;
        setUser(next);
        setError(null);
      } catch {
        if (active) {
          setUser(null);
          setError('Sign-in could not be completed. Try signing in again.');
        }
      } finally {
        if (active) {
          if (callback) window.history.replaceState({}, document.title, window.location.pathname);
          setIsLoading(false);
        }
      }
    };
    void loadUser();

    const expired = authManager.events.addAccessTokenExpired(() => {
      setUser(null);
    });
    const loaded = authManager.events.addUserLoaded((nextUser) => {
      setUser(nextUser);
    });
    return () => {
      active = false;
      expired();
      loaded();
    };
  }, []);

  const clearSession = useCallback(() => {
    setUser(null);
  }, []);

  const signIn = useCallback(async () => {
    setError(null);
    try {
      if (authManager) await authManager.signinRedirect();
    } catch {
      setError('Sign-in could not be started. Try again.');
    }
  }, []);

  const signOut = useCallback(async () => {
    if (!authManager) return;
    setUser(null);
    try {
      await authManager.signoutRedirect();
    } catch {
      setError('The local session ended, but remote sign-out could not be confirmed.');
    }
  }, []);

  const accessToken = user?.access_token ?? null;
  const groups = (
    user?.profile?.['cognito:groups'] ??
    (Array.isArray(user?.profile?.groups) ? user.profile.groups : [])
  );
  const isAdministrator =
    Array.isArray(groups) && groups.includes(ADMIN_GROUP);

  const value = useMemo<AuthContextValue>(() => ({
    error,
    isConfigured: Boolean(authManager),
    isLoading,
    user,
    accessToken,
    isAdministrator,
    signIn,
    signOut,
    clearSession,
  }), [accessToken, error, isAdministrator, isLoading, signIn, signOut, clearSession, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (value) return value;
  return {
    error: null,
    isConfigured: false,
    isLoading: false,
    user: null,
    accessToken: null,
    isAdministrator: false,
    signIn: async () => undefined,
    signOut: async () => undefined,
    clearSession: () => undefined,
  };
}
