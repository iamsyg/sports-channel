import { useCallback } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { AICommentaryPanel } from '../components/AICommentaryPanel';
import { AskMatchPanel } from '../components/AskMatchPanel';
import { BallFeed } from '../components/BallFeed';
import { ChatPanel } from '../components/ChatPanel';
import { PredictionPanel } from '../components/PredictionPanel';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { useMatchLive } from '../hooks/useMatchLive';
import { ApiError } from '../lib/apiClient';
import { useOptionalAuth } from '../lib/authContext';
import { fetchBallHistory } from '../lib/ballApi';
import { fetchMatch, setMatchPaused } from '../lib/matchApi';
import { mergeBallHistory } from '../lib/matchLive';
import { fetchScoreboard } from '../lib/scoreboardApi';
import { requestSimulation } from '../lib/simulationApi';
import type { BallHistoryResponse } from '../types/ball';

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
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link to="/matches" className="text-sm font-medium text-emerald-300 hover:underline">
          ← Back to matches
        </Link>
        {match.isSuccess ? (
          <nav aria-label="Match sections" className="flex flex-wrap gap-2 text-xs lg:hidden">
            <a href="#match-scoreboard" className="rounded-full border border-slate-700 px-2.5 py-1 text-slate-300">
              Score
            </a>
            <a href="#match-predictions" className="rounded-full border border-slate-700 px-2.5 py-1 text-slate-300">
              Predictions
            </a>
            <a href="#match-ask" className="rounded-full border border-slate-700 px-2.5 py-1 text-slate-300">
              Ask AI
            </a>
            <a href="#match-chat" className="rounded-full border border-slate-700 px-2.5 py-1 text-slate-300">
              Chat
            </a>
            <a href="#match-feed" className="rounded-full border border-slate-700 px-2.5 py-1 text-slate-300">
              Feed
            </a>
          </nav>
        ) : null}
      </div>

      {match.isPending ? (
        <p role="status" className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300">
          Loading match…
        </p>
      ) : null}
      {match.isError ? (
        <div role="alert" className="rounded-xl border border-rose-900/70 bg-rose-950/25 p-6 text-sm text-rose-200">
          <p>
            {match.error instanceof ApiError && match.error.status === 404
              ? 'Match not found.'
              : 'Unable to load match.'}
          </p>
          <button className="mt-2 font-medium text-emerald-300 underline" onClick={() => void match.refetch()}>
            Try again
          </button>
        </div>
      ) : null}

      {match.isSuccess ? (
        <>
          <article className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 sm:p-6">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-700/60 bg-emerald-950/40 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-300">
                    {match.data.status === 'live' ? (
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          match.data.is_paused ? 'bg-amber-400' : 'animate-pulse bg-emerald-400'
                        }`}
                        aria-hidden="true"
                      />
                    ) : null}
                    {match.data.is_demo ? 'DEMO · ' : ''}
                    {match.data.status}
                  </span>
                  {match.data.is_demo ? (
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                        match.data.is_paused
                          ? 'border-amber-700/60 bg-amber-950/40 text-amber-300'
                          : 'border-slate-700 bg-slate-950/70 text-slate-300'
                      }`}
                      aria-live="polite"
                    >
                      Match {match.data.is_paused ? 'paused' : 'running'}
                    </span>
                  ) : null}
                </div>

                <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-50">
                  {match.data.title}
                </h1>
                <p className="mt-1 text-base text-slate-300">
                  {match.data.team_a} <span className="text-slate-500">vs</span> {match.data.team_b}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
                  <span>{match.data.overs_per_innings} overs per innings</span>
                  <span aria-live="polite">
                    Live delivery: <strong className="text-slate-200">{liveStatusText}</strong> · seq #{live.lastProcessedSeq}
                  </span>
                </div>
              </div>

              {match.data.is_demo && user?.role === 'admin' ? (
                <div className="flex shrink-0 flex-wrap gap-2 lg:flex-col lg:items-stretch">
                  <button
                    type="button"
                    className="rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:opacity-60"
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
                    className="rounded-md border border-emerald-700 px-4 py-2 text-sm font-semibold text-emerald-200 transition-colors hover:bg-emerald-950/60 disabled:opacity-60"
                    disabled={pauseMatch.isPending || simulateMatch.isPending}
                    onClick={() => simulateMatch.mutate()}
                  >
                    {simulateMatch.isPending ? 'Starting…' : 'Ensure simulation is running'}
                  </button>
                </div>
              ) : null}
            </div>

            {pauseMatch.isError ? (
              <p className="mt-3 text-sm text-rose-300" role="alert">
                {pauseMatch.error instanceof ApiError
                  ? pauseMatch.error.message
                  : 'Unable to update match state.'}
              </p>
            ) : null}
            {simulateMatch.isSuccess ? (
              <p className="mt-3 text-sm text-emerald-300" role="status">
                Simulation is running.
              </p>
            ) : null}
            {simulateMatch.isError ? (
              <p className="mt-3 text-sm text-rose-300" role="alert">
                {simulateMatch.error instanceof ApiError
                  ? simulateMatch.error.message
                  : 'Unable to start the simulation.'}
              </p>
            ) : null}
            {isFeedStale ? (
              <p className="mt-3 rounded-lg border border-amber-800/60 bg-amber-950/30 px-3 py-2 text-xs text-amber-200" role="status">
                No new delivery has arrived for over 30 seconds. Live data may be delayed.
              </p>
            ) : null}
          </article>

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
            <div className="min-w-0 space-y-5 [&>*]:mt-0">
              <div id="match-scoreboard">
                {scoreboard.isPending ? (
                  <p role="status" className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-300">
                    Loading scoreboard…
                  </p>
                ) : null}
                {scoreboard.isError ? (
                  <div role="alert" className="rounded-xl border border-rose-900/70 bg-rose-950/25 p-5 text-sm text-rose-200">
                    <p>Unable to load scoreboard.</p>
                    <button
                      className="mt-2 font-medium text-emerald-300 underline"
                      onClick={() => void scoreboard.refetch()}
                    >
                      Try again
                    </button>
                  </div>
                ) : null}
                {scoreboard.isSuccess && scoreboard.data.innings.length > 0 ? (
                  <section className="grid gap-3 sm:grid-cols-2" aria-label="Scoreboard">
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
              </div>

              <AICommentaryPanel
                balls={history.data?.balls ?? EMPTY_BALLS}
                isPaused={match.data.is_paused}
              />

              <div id="match-feed" className="[&>*]:mt-0">
                <BallFeed
                  balls={history.data?.balls ?? EMPTY_BALLS}
                  isPending={history.isPending}
                  isError={history.isError}
                  onRetry={retryHistory}
                  isDemo={match.data.is_demo}
                  status={match.data.status}
                  lastUpdated={history.data?.balls[history.data.balls.length - 1]?.created_at}
                />
              </div>
            </div>

            <aside className="min-w-0 space-y-5 lg:sticky lg:top-20 [&>*]:mt-0" aria-label="Match interactions">
              {scoreboard.isSuccess ? (
                <div id="match-predictions" className="[&>*]:mt-0">
                  <PredictionPanel match={match.data} />
                </div>
              ) : null}
              <div id="match-ask" className="[&>*]:mt-0">
                <AskMatchPanel matchId={match.data.id} />
              </div>
              <div id="match-chat" className="[&>*]:mt-0">
                <ChatPanel matchId={match.data.id} />
              </div>
            </aside>
          </div>
        </>
      ) : null}
    </section>
  );
}
