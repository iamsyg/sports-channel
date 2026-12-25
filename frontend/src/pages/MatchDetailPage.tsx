import { useQuery } from '@tanstack/react-query';
import { BallFeed } from '../components/BallFeed';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { Link, useParams } from 'react-router-dom';
import { adaptBallHistoryToScoreboard } from '../lib/scoreboardAdapter';
import { ApiError } from '../lib/apiClient';
import { fetchBallHistory } from '../lib/ballApi';
import { fetchMatch } from '../lib/matchApi';

export function MatchDetailPage() {
  const { id } = useParams();
  const match = useQuery({
    queryKey: ['match', id],
    queryFn: () => fetchMatch(id!),
    enabled: Boolean(id),
  });
  const history = useQuery({
    queryKey: ['match', id, 'balls', 0],
    queryFn: () => fetchBallHistory(match.data!.id, 0),
    enabled: match.isSuccess,
  });

  return (
    <section>
      <Link to="/matches" className="text-sm text-emerald-300 underline">
        Back to matches
      </Link>
      {match.isPending ? (
        <p role="status" className="mt-4">
          Loading match…
        </p>
      ) : null}
      {match.isError ? (
        <div role="alert" className="mt-4">
          <p>
            {match.error instanceof ApiError && match.error.status === 404
              ? 'Match not found.'
              : 'Unable to load match.'}
          </p>
          <button className="mt-2 text-emerald-300 underline" onClick={() => void match.refetch()}>
            Try again
          </button>
        </div>
      ) : null}
      {match.isSuccess ? (
        <>
          <article className="mt-4 rounded-xl border border-slate-800 bg-slate-900/60 p-6">
            <p className="text-xs font-semibold uppercase text-emerald-300">{match.data.status}</p>
            <h1 className="mt-2 text-2xl font-semibold text-slate-50">{match.data.title}</h1>
            <p className="mt-2 text-slate-300">
              {match.data.team_a} vs {match.data.team_b}
            </p>
            <p className="mt-2 text-sm text-slate-400">
              {match.data.overs_per_innings} overs per innings
            </p>
            {match.data.current_innings_number !== null ? (
              <p className="mt-2 text-sm text-slate-400">
                Innings {match.data.current_innings_number}
              </p>
            ) : null}
          </article>
          {history.isSuccess &&
          match.data.current_innings_number !== null &&
          history.data.balls.some(
            (ball) => ball.innings_number === match.data.current_innings_number,
          ) ? (
            <div className="mt-5">
              <ScoreboardCard
                innings={
                  adaptBallHistoryToScoreboard(
                    match.data.id,
                    match.data.current_innings_number,
                    match.data.overs_per_innings,
                    history.data.balls,
                  ).innings[0]
                }
              />
            </div>
          ) : null}
          <BallFeed
            balls={history.data?.balls ?? []}
            isPending={history.isPending}
            isError={history.isError}
            onRetry={() => void history.refetch()}
          />
        </>
      ) : null}
    </section>
  );
}
