import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../lib/authContext';
import type { UserRole } from '../types/auth';

interface RoleGuardProps {
  allowedRoles: UserRole[];
  children: ReactNode;
}

/**
 * Usability-only client-side role gate.
 * Real authorization is always enforced on the backend.
 */
export function RoleGuard({ allowedRoles, children }: RoleGuardProps) {
  const { isAuthenticated, user } = useAuth();

  if (!isAuthenticated || !user) {
    return (
      <section className="mx-auto max-w-md rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <p className="text-xs font-medium uppercase tracking-wider text-amber-400">
          Authentication required
        </p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-50">Sign in needed</h1>
        <p className="mt-2 text-sm text-slate-300">
          Please sign in with an authorized account to view this page.
        </p>
        <Link
          to="/login"
          className="mt-4 inline-flex items-center rounded-md bg-emerald-500 px-4 py-2 text-sm font-medium text-slate-950 transition-colors hover:bg-emerald-400"
        >
          Go to Sign in
        </Link>
      </section>
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <section
        role="alert"
        className="mx-auto max-w-md rounded-xl border border-rose-900/70 bg-rose-950/25 p-6"
      >
        <p className="text-xs font-medium uppercase tracking-wider text-rose-400">403 Forbidden</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-50">
          Admin access required
        </h1>
        <p className="mt-2 text-sm text-slate-300">
          Your account (<span className="font-medium text-slate-100">{user.role}</span>) does not
          have permission to access this area.
        </p>
        <Link
          to="/"
          className="mt-4 inline-flex items-center rounded-md border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-800"
        >
          Back to Home
        </Link>
      </section>
    );
  }

  return <>{children}</>;
}
