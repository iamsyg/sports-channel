import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { fetchMatches } from '../lib/matchApi';
import type { MatchSummary } from '../types/match';

type StatusFilter = 'all' | 'live' | 'scheduled' | 'completed';

const STATUS_FILTERS: { id: StatusFilter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'live', label: 'Live' },
  { id: 'scheduled', label: 'Scheduled' },
  { id: 'completed', label: 'Completed' },
];

export function MatchCard({ match }: { match: MatchSummary }) {
  const isLive = match.status === 'live';
  const badgeClasses = isLive
    ? match.is_paused
      ? 'border-amber-700/60 bg-amber-950/40 text-amber-300'
      : 'border-emerald-700/60 bg-emerald-950/40 text-emerald-300'
    : 'border-slate-700 bg-slate-900 text-slate-300';

  return (
    <Link
      to={`/matches/${match.id}`}
      className="group flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-5 transition-colors hover:border-emerald-500/80 hover:bg-slate-900/90"
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${badgeClasses}`}
          >
            {isLive ? (
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  match.is_paused ? 'bg-amber-400' : 'animate-pulse bg-emerald-400'
                }`}
                aria-hidden="true"
              />
            ) : null}
            {isLive && match.is_paused ? 'live · paused' : match.status}
          </span>
          {match.is_demo ? (
            <span className="rounded-md border border-slate-700 bg-slate-950/80 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
              Demo
            </span>
          ) : null}
        </div>

        <h2 className="mt-3 text-lg font-semibold text-slate-50 group-hover:text-emerald-200">
          {match.title}
        </h2>
        <p className="mt-1.5 text-sm font-medium text-slate-200">
          {match.team_a} <span className="text-slate-500">vs</span> {match.team_b}
        </p>
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-3 text-xs text-slate-400">
        <span>{match.overs_per_innings} overs per innings</span>
        <span className="font-medium text-emerald-300 group-hover:translate-x-0.5 transition-transform">
          Open match →
        </span>
      </div>
    </Link>
  );
}

export function MatchesPage() {
  const [filter, setFilter] = useState<StatusFilter>('all');
  const matches = useQuery({ queryKey: ['matches'], queryFn: fetchMatches });

  const filteredMatches =
    matches.data?.filter((match) => filter === 'all' || match.status === filter) ?? [];

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Matches</h1>
          <p className="mt-1 text-sm text-slate-400">
            Follow live ball-by-ball action, make over predictions, and join fan chat.
          </p>
        </div>

        {matches.isSuccess && matches.data.length > 0 ? (
          <div
            role="tablist"
            aria-label="Filter matches by status"
            className="inline-flex flex-wrap gap-1.5 rounded-lg border border-slate-800 bg-slate-900/70 p-1"
          >
            {STATUS_FILTERS.map((item) => (
              <button
                key={item.id}
                role="tab"
                type="button"
                aria-selected={filter === item.id}
                onClick={() => setFilter(item.id)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                  filter === item.id
                    ? 'bg-emerald-500 text-slate-950'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-slate-100'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {matches.isPending ? (
        <p role="status" className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300">
          Loading matches…
        </p>
      ) : null}
      {matches.isError ? (
        <div
          role="alert"
          className="rounded-xl border border-rose-900/70 bg-rose-950/25 p-6 text-sm text-rose-200"
        >
          <p>Unable to load matches.</p>
          <button
            className="mt-2 font-medium text-emerald-300 underline"
            onClick={() => void matches.refetch()}
          >
            Try again
          </button>
        </div>
      ) : null}
      {matches.isSuccess && matches.data.length === 0 ? (
        <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300">
          No matches available.
        </p>
      ) : null}
      {matches.isSuccess && matches.data.length > 0 && filteredMatches.length === 0 ? (
        <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
          No {filter} matches right now.
        </p>
      ) : null}
      {matches.isSuccess && filteredMatches.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredMatches.map((match) => (
            <MatchCard key={match.id} match={match} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
