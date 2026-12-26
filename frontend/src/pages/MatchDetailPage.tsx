import { useCallback } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BallFeed } from '../components/BallFeed';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { Link, useParams } from 'react-router-dom';
import { ApiError } from '../lib/apiClient';
import { fetchBallHistory } from '../lib/ballApi';
import { fetchMatch } from '../lib/matchApi';
import { mergeBallHistory } from '../lib/matchLive';
import { fetchScoreboard } from '../lib/scoreboardApi';
import { useMatchLive } from '../hooks/useMatchLive';
import { PredictionPanel } from '../components/PredictionPanel';
import { ChatPanel } from '../components/ChatPanel';
import type { BallHistoryResponse } from '../types/ball';
import { useOptionalAuth } from '../lib/authContext';
import { setMatchPaused } from '../lib/matchApi';
import { AICommentaryPanel } from '../components/AICommentaryPanel';
import { AskMatchPanel } from '../components/AskMatchPanel';
import { requestSimulation } from '../lib/simulationApi';

const EMPTY_BALLS: BallHistoryResponse['balls'] = [];

export function MatchDetailPage() {
  const { id } = useParams();
  const queryClient = useQueryClient();
  const user = useOptionalAuth()?.user;
  const match = useQuery({
    queryKey: ['match', id],
    queryFn: () => fetchMatch(id!),
    enabled: Boolean(id),
    refetchInterval: 3_000,
  });
  const historyQueryKey = ['match', id, 'balls', 0] as const;
  const initialHistory = queryClient.getQueryData<BallHistoryResponse>(historyQueryKey);
  const currentSeq = initialHistory?.balls[initialHistory.balls.length - 1]?.seq ?? 0;
  const live = useMatchLive(
    match.data?.id ?? '',
    match.isSuccess && initialHistory !== undefined,
    currentSeq,
  );
  const history = useQuery({
    queryKey: historyQueryKey,
    queryFn: async () => {
      const response = await fetchBallHistory(match.data!.id, 0);
      return mergeBallHistory(
        queryClient.getQueryData<BallHistoryResponse>(historyQueryKey),
        response,
      );
    },
    enabled: match.isSuccess,
    refetchInterval: live.status === 'connected' ? false : 3_000,
  });
  const scoreboard = useQuery({
    queryKey: ['match', id, 'scoreboard'],
    queryFn: () => fetchScoreboard(match.data!.id),
    enabled: match.isSuccess,
    refetchInterval: live.status === 'connected' ? false : 3_000,
  });
  const liveStatusText = live.status.replace('_', ' ');
  const latestBallAt = history.data?.balls[history.data.balls.length - 1]?.created_at;
  const isFeedStale = Boolean(
    latestBallAt &&
      match.data?.status === 'live' &&
      !match.data.is_paused &&
      Date.now() - new Date(latestBallAt).getTime() > 30_000,
  );
  const refetchHistory = history.refetch;
  const retryHistory = useCallback(() => void refetchHistory(), [refetchHistory]);
  const pauseMatch = useMutation({
    mutationFn: (paused: boolean) => setMatchPaused(match.data!.id, paused),
    onSuccess: (updated) => queryClient.setQueryData(['match', id], updated),
  });
  const simulateMatch = useMutation({
    mutationFn: () => requestSimulation(match.data!.id),
    onSuccess: () => {
      void match.refetch();
    },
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
            <p className="text-xs font-semibold uppercase text-emerald-300">
              {match.data.is_demo ? 'DEMO · ' : ''}
              {match.data.status}
            </p>
            <h1 className="mt-2 text-2xl font-semibold text-slate-50">{match.data.title}</h1>
            <p className="mt-2 text-slate-300">
              {match.data.team_a} vs {match.data.team_b}
            </p>
            <p className="mt-2 text-sm text-slate-400">
              {match.data.overs_per_innings} overs per innings
            </p>
            {match.data.is_demo ? (
              <p className="mt-2 text-sm font-medium text-amber-300" aria-live="polite">
                Match {match.data.is_paused ? 'paused' : 'running'}
              </p>
            ) : null}
            {match.data.is_demo && user?.role === 'admin' ? (
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  className="rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
                  disabled={pauseMatch.isPending || simulateMatch.isPending}
                  onClick={() => pauseMatch.mutate(!match.data!.is_paused)}
                >
                  {pauseMatch.isPending
                    ? 'Updating…'
                    : match.data.is_paused
                      ? 'Resume match'
                      : 'Pause match'}
                </button>
                <button
                  type="button"
                  className="rounded-md border border-emerald-700 px-4 py-2 text-sm font-semibold text-emerald-200 disabled:opacity-60"
                  disabled={pauseMatch.isPending || simulateMatch.isPending}
                  onClick={() => simulateMatch.mutate()}
                >
                  {simulateMatch.isPending ? 'Starting…' : 'Ensure simulation is running'}
                </button>
              </div>
            ) : null}
            {pauseMatch.isError ? (
              <p className="mt-2 text-sm text-rose-300" role="alert">
                {pauseMatch.error instanceof ApiError
                  ? pauseMatch.error.message
                  : 'Unable to update match state.'}
              </p>
            ) : null}
            {simulateMatch.isSuccess ? (
              <p className="mt-2 text-sm text-emerald-300" role="status">
                Simulation is running.
              </p>
            ) : null}
            {simulateMatch.isError ? (
              <p className="mt-2 text-sm text-rose-300" role="alert">
                {simulateMatch.error instanceof ApiError
                  ? simulateMatch.error.message
                  : 'Unable to start the simulation.'}
              </p>
            ) : null}
          </article>
          <p className="mt-3 text-xs text-slate-400" aria-live="polite">
            Live delivery: {liveStatusText} · last sequence #{live.lastProcessedSeq}
          </p>
          {isFeedStale ? (
            <p className="mt-1 text-xs text-amber-300" role="status">
              No new delivery has arrived for over 30 seconds. Live data may be delayed.
            </p>
          ) : null}
          <a href="#match-chat" className="mt-3 inline-block text-sm text-emerald-300 underline">
            Jump to fan chat
          </a>
          {scoreboard.isPending ? (
            <p role="status" className="mt-4">
              Loading scoreboard…
            </p>
          ) : null}
          {scoreboard.isError ? (
            <div role="alert" className="mt-4">
              <p>Unable to load scoreboard.</p>
              <button
                className="mt-2 text-emerald-300 underline"
                onClick={() => void scoreboard.refetch()}
              >
                Try again
              </button>
            </div>
          ) : null}
          {scoreboard.isSuccess && scoreboard.data.innings.length > 0 ? (
            <section className="mt-5 grid gap-3 sm:grid-cols-2" aria-label="Scoreboard">
              {scoreboard.data.innings.map((innings) => (
                <ScoreboardCard
                  key={`${innings.cycle_number}-${innings.innings_number}`}
                  innings={innings}
                  isCurrent={
                    innings.cycle_number === scoreboard.data.current_cycle_number &&
                    innings.innings_number === scoreboard.data.current_innings_number
                  }
                />
              ))}
            </section>
          ) : null}
          {scoreboard.isSuccess ? (
            <PredictionPanel match={match.data} />
          ) : null}
          <AskMatchPanel matchId={match.data.id} />
          <ChatPanel matchId={match.data.id} />
          <AICommentaryPanel
            balls={history.data?.balls ?? EMPTY_BALLS}
            isPaused={match.data.is_paused}
          />
          <BallFeed
            balls={history.data?.balls ?? EMPTY_BALLS}
            isPending={history.isPending}
            isError={history.isError}
            onRetry={retryHistory}
            isDemo={match.data.is_demo}
            status={match.data.status}
            lastUpdated={history.data?.balls[history.data.balls.length - 1]?.created_at}
          />
        </>
      ) : null}
    </section>
  );
}
