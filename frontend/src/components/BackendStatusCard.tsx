import { useQuery } from '@tanstack/react-query';
import { ApiError } from '../lib/apiClient';
import { fetchFoundationPing } from '../lib/foundation';

export function BackendStatusCard() {
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['foundation-ping'],
    queryFn: fetchFoundationPing,
  });

  if (isLoading) {
    return (
      <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-300">
        Checking backend connection…
      </div>
    );
  }

  if (isError) {
    const message =
      error instanceof ApiError
        ? `${error.message} (HTTP ${error.status})`
        : error instanceof Error
          ? error.message
          : 'Unable to reach the backend API.';

    return (
      <div
        role="alert"
        className="mt-4 rounded-lg border border-rose-900/70 bg-rose-950/30 p-4 text-sm text-rose-200"
      >
        <p className="font-medium text-rose-100">Backend unreachable</p>
        <p className="mt-1 text-xs text-rose-200/90">{message}</p>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="mt-3 rounded-md border border-rose-700/70 bg-rose-900/40 px-3 py-1.5 text-xs font-medium text-rose-100 transition-colors hover:bg-rose-900/70 disabled:opacity-50"
        >
          {isFetching ? 'Retrying…' : 'Retry connection'}
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
        No connectivity response received from backend.
      </div>
    );
  }

  return (
    <div className="mt-4 rounded-lg border border-emerald-900/70 bg-emerald-950/25 p-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" aria-hidden="true" />
          <span className="font-medium text-emerald-200">Backend connected</span>
        </div>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="rounded-md border border-emerald-800/70 bg-emerald-950/50 px-2.5 py-1 text-xs font-medium text-emerald-200 transition-colors hover:bg-emerald-900/50 disabled:opacity-50"
        >
          {isFetching ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <dl className="mt-3 grid grid-cols-1 gap-2 text-xs sm:grid-cols-3">
        <div>
          <dt className="text-slate-400">Service</dt>
          <dd className="font-medium text-slate-100">{data.service}</dd>
        </div>
        <div>
          <dt className="text-slate-400">Environment</dt>
          <dd className="font-medium text-slate-100">{data.environment}</dd>
        </div>
        <div>
          <dt className="text-slate-400">Status</dt>
          <dd className="font-medium text-emerald-300">{data.status}</dd>
        </div>
      </dl>

      {data.temporary ? (
        <p className="mt-3 text-xs text-slate-400">
          Connected via temporary foundation route <code>/api/v1/foundation-ping</code>.
        </p>
      ) : null}
    </div>
  );
}
