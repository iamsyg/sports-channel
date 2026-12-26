import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { RoleGuard } from '../components/RoleGuard';
import { ApiError, apiClient } from '../lib/apiClient';
import { useAuth } from '../lib/authContext';
import { fetchMatches, setMatchPaused } from '../lib/matchApi';
import { requestSimulation } from '../lib/simulationApi';
import type { MatchSummary } from '../types/match';

interface AdminCheckResponse {
  status: string;
  role: string;
}

export function AdminSimulationControls({ match }: { match: MatchSummary }) {
  const queryClient = useQueryClient();
  const matchQueryKey = ['match', match.id];
  const matchesQueryKey = ['matches'];
  const pause = useMutation({
    mutationFn: () => setMatchPaused(match.id, !match.is_paused),
    onSuccess: (updated) => {
      queryClient.setQueryData(matchQueryKey, updated);
      void queryClient.invalidateQueries({ queryKey: matchesQueryKey });
    },
  });
  const simulate = useMutation({
    mutationFn: () => requestSimulation(match.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: matchesQueryKey });
    },
  });

  return (
    <section className="mt-5 rounded-xl border border-slate-800 bg-slate-950/50 p-4" aria-labelledby="admin-simulation-title">
      <h2 id="admin-simulation-title" className="font-semibold text-slate-100">
        Match simulation
      </h2>
      <p className="mt-1 text-sm text-slate-400">
        {match.title} · {match.is_paused ? 'Paused' : 'Running'}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          disabled={pause.isPending || simulate.isPending}
          onClick={() => pause.mutate()}
          className="rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50"
        >
          {pause.isPending ? 'Updating…' : match.is_paused ? 'Resume match' : 'Pause match'}
        </button>
        <button
          type="button"
          disabled={pause.isPending || simulate.isPending}
          onClick={() => simulate.mutate()}
          className="rounded-md border border-emerald-700 px-4 py-2 text-sm font-semibold text-emerald-200 disabled:opacity-50"
        >
          {simulate.isPending ? 'Starting…' : 'Ensure simulation is running'}
        </button>
        <Link to={`/matches/${encodeURIComponent(match.id)}`} className="px-2 py-2 text-sm text-emerald-300 underline">
          Open match
        </Link>
      </div>
      {pause.isError ? (
        <p className="mt-2 text-sm text-rose-300" role="alert">
          {pause.error instanceof ApiError ? pause.error.message : 'Unable to update match state.'}
        </p>
      ) : null}
      {simulate.isSuccess ? (
        <p className="mt-2 text-sm text-emerald-300" role="status">
          Simulation is running.
        </p>
      ) : null}
      {simulate.isError ? (
        <p className="mt-2 text-sm text-rose-300" role="alert">
          {simulate.error instanceof ApiError
            ? simulate.error.message
            : 'Unable to start the simulation.'}
        </p>
      ) : null}
    </section>
  );
}

function AdminPanelContent() {
  const { user } = useAuth();
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin-check'],
    queryFn: () => apiClient.get<AdminCheckResponse>('/api/auth/admin/check'),
    enabled: user?.role === 'admin',
  });
  const matches = useQuery({
    queryKey: ['matches'],
    queryFn: fetchMatches,
    enabled: user?.role === 'admin' && data?.role === 'admin',
    refetchInterval: 3_000,
  });

  const demoMatch = matches.data?.find((match) => match.is_demo);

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
        Demo simulation controls are available below.
      </p>
      {matches.isPending ? (
        <p className="mt-4 text-sm text-slate-400" role="status">Loading demo match…</p>
      ) : null}
      {matches.isError ? (
        <div className="mt-4 text-sm" role="alert">
          <p className="text-rose-300">Unable to load the demo match.</p>
          <button
            type="button"
            className="mt-2 text-emerald-300 underline"
            onClick={() => void matches.refetch()}
          >
            Try again
          </button>
        </div>
      ) : null}
      {matches.isSuccess ? (
        demoMatch ? (
          <AdminSimulationControls match={demoMatch} />
        ) : (
          <p className="mt-4 text-sm text-slate-400">No demo match is available.</p>
        )
      ) : null}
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
