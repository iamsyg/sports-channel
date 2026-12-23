import type { AuthUser } from '../types/auth';

const AUTH_STORAGE_KEY = 'krikbuzz.auth';

export interface StoredAuthState {
  token: string | null;
  user: AuthUser | null;
}

export function readStoredAuth(): StoredAuthState {
  try {
    const raw = window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
      return { token: null, user: null };
    }
    const parsed = JSON.parse(raw) as Partial<StoredAuthState>;
    if (typeof parsed.token === 'string' && parsed.user && typeof parsed.user.id === 'string') {
      return { token: parsed.token, user: parsed.user };
    }
    return { token: null, user: null };
  } catch {
    return { token: null, user: null };
  }
}

export function writeStoredAuth(state: StoredAuthState): void {
  try {
    window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage write errors (e.g., private browsing quota limits).
  }
}

export function clearStoredAuth(): void {
  try {
    window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
  } catch {
    // Ignore storage removal errors.
  }
}

export function getStoredAuthToken(): string | null {
  return readStoredAuth().token;
}
