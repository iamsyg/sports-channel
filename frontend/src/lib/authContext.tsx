import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { setUnauthorizedHandler } from './apiClient';
import type { AuthResponse, AuthUser } from '../types/auth';
import {
  clearStoredAuth,
  readStoredAuth,
  writeStoredAuth,
  type StoredAuthState,
} from './authStorage';

interface AuthContextValue extends StoredAuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  setAuth: (response: AuthResponse) => void;
  clearAuth: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [auth, setAuthState] = useState<StoredAuthState>(() => readStoredAuth());

  const setAuth = useCallback((response: AuthResponse) => {
    const nextState: StoredAuthState = {
      token: response.token,
      user: response.user,
    };
    setAuthState(nextState);
    writeStoredAuth(nextState);
  }, []);

  const clearAuth = useCallback(() => {
    setAuthState({ token: null, user: null });
    clearStoredAuth();
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(clearAuth);
    return () => {
      setUnauthorizedHandler(null);
    };
  }, [clearAuth]);

  const value = useMemo<AuthContextValue>(
    () => ({
      token: auth.token,
      user: auth.user,
      isAuthenticated: Boolean(auth.token && auth.user),
      setAuth,
      clearAuth,
    }),
    [auth, setAuth, clearAuth],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

// Optional-auth surfaces can render a signed-out state outside the app shell too.
// eslint-disable-next-line react-refresh/only-export-components
export function useOptionalAuth(): AuthContextValue | null {
  return useContext(AuthContext) ?? null;
}
