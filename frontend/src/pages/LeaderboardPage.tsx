import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { fetchMatches } from '../lib/matchApi';
import { fetchLeaderboard, fetchMyPredictions } from '../lib/predictionApi';
import { useOptionalAuth } from '../lib/authContext';

export function LeaderboardPage() {
  const [selectedMatchId, setSelectedMatchId] = useState('');
  const user = useOptionalAuth()?.user ?? null;
  const matches = useQuery({ queryKey: ['matches'], queryFn: fetchMatches });
  const defaultMatchId =
    matches.data?.find((match) => match.status === 'live')?.id ?? matches.data?.[0]?.id ?? '';
  const matchId = selectedMatchId || defaultMatchId;
  const selectedMatch = matches.data?.find((match) => match.id === matchId);
  const leaderboard = useQuery({
    queryKey: ['match', matchId, 'leaderboard'],
    queryFn: () => fetchLeaderboard(matchId),
    enabled: Boolean(matchId),
    refetchInterval: 5_000,
  });
  const myPredictions = useQuery({
    queryKey: ['match', matchId, 'my-predictions', user?.id],
    queryFn: () => fetchMyPredictions(matchId),
    enabled: Boolean(matchId && user?.role === 'fan'),
    refetchInterval: 5_000,
  });
  const ownEntry = leaderboard.data?.entries.find((entry) => entry.user_id === user?.id);

  return (
    <section>
      <h1 className="text-2xl font-semibold text-slate-50">Prediction leaderboard</h1>
      {matches.isPending ? <p className="mt-4" role="status">Loading matches…</p> : null}
      {matches.isError ? <p className="mt-4 text-rose-300" role="alert">Unable to load matches.</p> : null}
      {matches.data?.length ? (
        <label className="mt-4 block text-sm text-slate-300">
          Match
          <select
            className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-slate-100 sm:max-w-md"
            value={matchId}
            onChange={(event) => setSelectedMatchId(event.target.value)}
          >
            {matches.data.map((match) => (
              <option key={match.id} value={match.id}>{match.title}</option>
            ))}
          </select>
        </label>
      ) : null}
      {selectedMatch ? (
        <p className="mt-3 text-sm text-slate-400">{selectedMatch.team_a} vs {selectedMatch.team_b}</p>
      ) : null}

      {user?.role === 'fan' ? (
        <article className="mt-5 rounded-xl border border-emerald-900/70 bg-emerald-950/20 p-4">
          <h2 className="text-sm font-medium text-emerald-200">Your score</h2>
          <p className="mt-1 text-2xl font-semibold text-slate-50">{ownEntry?.points ?? 0} points</p>
          <p className="mt-1 text-xs text-slate-400">
            {ownEntry?.scored_count ?? 0} scored · {ownEntry?.correct_count ?? 0} exact predictions
          </p>
        </article>
      ) : (
        <p className="mt-5 text-sm text-slate-400">
          <Link className="text-emerald-300 underline" to="/login">Log in as a fan</Link> to see your score and prediction outcomes.
        </p>
      )}

      <section className="mt-5 overflow-hidden rounded-xl border border-slate-800 bg-slate-900/60" aria-label="Leaderboard rankings">
        <h2 className="border-b border-slate-800 px-4 py-3 font-semibold text-slate-50">Rankings</h2>
        {leaderboard.isPending && matchId ? <p className="p-4" role="status">Loading leaderboard…</p> : null}
        {leaderboard.isError ? <p className="p-4 text-rose-300" role="alert">Unable to load leaderboard.</p> : null}
        {leaderboard.data?.entries.length === 0 ? (
          <p className="p-4 text-sm text-slate-400">No predictions have been scored yet.</p>
        ) : null}
        {leaderboard.data?.entries.length ? (
          <ol>
            {leaderboard.data.entries.map((entry) => (
              <li
                key={entry.user_id}
                className={`grid grid-cols-[3rem_1fr_auto] items-center gap-3 border-b border-slate-800 px-4 py-3 last:border-0 ${entry.user_id === user?.id ? 'bg-emerald-950/30' : ''}`}
              >
                <span className="text-sm font-semibold text-slate-400">#{entry.rank}</span>
                <span className="min-w-0 truncate text-sm text-slate-100">
                  {entry.fan_name}{entry.user_id === user?.id ? ' (you)' : ''}
                </span>
                <span className="text-sm font-semibold text-emerald-300">{entry.points} pts</span>
              </li>
            ))}
          </ol>
        ) : null}
      </section>

      {user?.role === 'fan' ? (
        <section className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60" aria-label="Your prediction outcomes">
          <h2 className="border-b border-slate-800 px-4 py-3 font-semibold text-slate-50">Your recent outcomes</h2>
          {myPredictions.isPending && matchId ? <p className="p-4" role="status">Loading your predictions…</p> : null}
          {myPredictions.isError ? <p className="p-4 text-rose-300" role="alert">Unable to load your outcomes.</p> : null}
          {myPredictions.data?.length === 0 ? <p className="p-4 text-sm text-slate-400">No predictions submitted for this match yet.</p> : null}
          {myPredictions.data?.length ? (
            <ul>
              {myPredictions.data.map((prediction) => (
                <li key={prediction.id} className="grid grid-cols-[1fr_auto] gap-2 border-b border-slate-800 px-4 py-3 text-sm last:border-0">
                  <span className="text-slate-200">
                    Innings {prediction.innings} · Over {prediction.over}: {prediction.bucket}
                    {prediction.actual_bucket ? ` → ${prediction.actual_bucket} (${prediction.actual_runs} runs)` : ' · awaiting over completion'}
                  </span>
                  <span className="font-semibold text-emerald-300">
                    {prediction.points === null ? '—' : `${prediction.points} pts`}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}
    </section>
  );
}
