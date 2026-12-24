import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { fetchMatches } from '../lib/matchApi';
import type { MatchSummary } from '../types/match';

export function MatchCard({ match }: { match: MatchSummary }) {
  return (
    <Link
      to={`/matches/${match.id}`}
      className="block rounded-xl border border-slate-800 bg-slate-900/60 p-5 transition-colors hover:border-emerald-500"
    >
      <span className="text-xs font-semibold uppercase tracking-wide text-emerald-300">
        {match.status}
      </span>
      <h2 className="mt-2 text-lg font-semibold text-slate-50">{match.title}</h2>
      <p className="mt-1 text-sm text-slate-300">
        {match.team_a} vs {match.team_b}
      </p>
      <p className="mt-2 text-xs text-slate-400">{match.overs_per_innings} overs per innings</p>
    </Link>
  );
}

export function MatchesPage() {
  const matches = useQuery({ queryKey: ['matches'], queryFn: fetchMatches });

  return (
    <section>
      <h1 className="mb-4 text-2xl font-semibold text-slate-50">Matches</h1>
      {matches.isPending ? <p role="status">Loading matches…</p> : null}
      {matches.isError ? (
        <div role="alert" className="text-slate-300">
          <p>Unable to load matches.</p>
          <button
            className="mt-2 text-emerald-300 underline"
            onClick={() => void matches.refetch()}
          >
            Try again
          </button>
        </div>
      ) : null}
      {matches.isSuccess && matches.data.length === 0 ? <p>No matches available.</p> : null}
      {matches.isSuccess ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {matches.data.map((match) => (
            <MatchCard key={match.id} match={match} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
