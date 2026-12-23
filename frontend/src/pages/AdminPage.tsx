import { useQuery } from '@tanstack/react-query';
import { RoleGuard } from '../components/RoleGuard';
import { ApiError, apiClient } from '../lib/apiClient';
import { useAuth } from '../lib/authContext';

interface AdminCheckResponse {
  status: string;
  role: string;
}

function AdminPanelContent() {
  const { user } = useAuth();
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin-check'],
    queryFn: () => apiClient.get<AdminCheckResponse>('/api/auth/admin/check'),
    enabled: user?.role === 'admin',
  });

  if (isLoading) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300">
        Verifying admin permissions…
      </section>
    );
  }

  if (isError) {
    const message =
      error instanceof ApiError ? error.message : 'Unable to verify admin permissions.';
    return (
      <section
        role="alert"
        className="rounded-xl border border-rose-900/70 bg-rose-950/25 p-6 text-sm text-rose-200"
      >
        <p className="font-medium text-rose-100">Access denied</p>
        <p className="mt-1 text-xs">{message}</p>
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-emerald-900/70 bg-slate-900/60 p-6">
      <div className="flex items-center gap-2 text-emerald-300">
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" aria-hidden="true" />
        <p className="text-xs font-medium uppercase tracking-wider">Admin verified</p>
      </div>
      <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-50">Admin console</h1>
      <p className="mt-2 text-sm text-slate-300">
        Backend confirmed <span className="font-medium text-slate-100">{data?.role}</span> access.
        Match simulation controls will be added in a later feature.
      </p>
    </section>
  );
}

export function AdminPage() {
  return (
    <RoleGuard allowedRoles={['admin']}>
      <AdminPanelContent />
    </RoleGuard>
  );
}
