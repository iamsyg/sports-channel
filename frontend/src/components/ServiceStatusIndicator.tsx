import { useQuery } from '@tanstack/react-query';
import { fetchHealth } from '../lib/health';

export function ServiceStatusIndicator() {
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    enabled: import.meta.env.DEV,
  });

  if (!import.meta.env.DEV) {
    return null;
  }

  if (isLoading) {
    return (
      <div
        role="status"
        className="mt-4 inline-flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs text-slate-300"
      >
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-400" aria-hidden="true" />
        <span>Checking service status…</span>
      </div>
    );
  }

  const isHealthy = !isError && data?.status === 'ok';

  if (!isHealthy) {
    return (
      <div
        role="alert"
        className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border border-rose-900/70 bg-rose-950/30 px-3 py-2 text-xs text-rose-200"
      >
        <span className="inline-flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-rose-400" aria-hidden="true" />
          <span className="font-medium text-rose-100">Service unavailable</span>
        </span>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="rounded border border-rose-700/70 bg-rose-900/40 px-2 py-0.5 text-xs font-medium text-rose-100 transition-colors hover:bg-rose-900/70 disabled:opacity-50"
        >
          {isFetching ? 'Retrying…' : 'Retry'}
        </button>
      </div>
    );
  }

  return (
    <div
      role="status"
      className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border border-emerald-900/70 bg-emerald-950/25 px-3 py-2 text-xs text-emerald-200"
    >
      <span className="inline-flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
        <span className="font-medium">Service healthy</span>
      </span>
      <span className="text-slate-400">Dev indicator · GET /api/health</span>
      <button
        type="button"
        onClick={() => void refetch()}
        disabled={isFetching}
        className="rounded border border-emerald-800/70 bg-emerald-950/50 px-2 py-0.5 text-xs font-medium text-emerald-200 transition-colors hover:bg-emerald-900/50 disabled:opacity-50"
      >
        {isFetching ? 'Checking…' : 'Refresh'}
      </button>
    </div>
  );
}
