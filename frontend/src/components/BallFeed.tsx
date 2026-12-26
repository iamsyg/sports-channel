import { memo } from 'react';
import type { BallEvent } from '../types/ball';

function deliveryLabel(ball: BallEvent): string {
  const over = `${ball.over_number}.${ball.ball_in_over}`;
  const totalRuns = ball.runs_off_bat + ball.extra_runs;
  const outcome = ball.is_wicket
    ? `Wicket · ${ball.wicket_type?.replaceAll('_', ' ')} · ${totalRuns} total`
    : ball.extra_type
      ? `${totalRuns} run${totalRuns === 1 ? '' : 's'} · ${ball.extra_type.replaceAll('_', ' ')}`
      : `${ball.runs_off_bat} run${ball.runs_off_bat === 1 ? '' : 's'}`;
  return `${over} · ${outcome}`;
}

export const BallFeed = memo(function BallFeed({
  balls,
  isPending,
  isError,
  onRetry,
  isDemo,
  status,
  lastUpdated,
}: {
  balls: BallEvent[];
  isPending: boolean;
  isError: boolean;
  onRetry: () => void;
  isDemo: boolean;
  status: string;
  lastUpdated?: string;
}) {
  const recentBalls = balls.slice(-50).reverse();

  return (
    <section className="mt-5" aria-labelledby="ball-feed-heading">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="ball-feed-heading" className="text-lg font-semibold text-slate-50">
          Ball by ball
        </h2>
        <p className="text-xs text-emerald-300">
          {isDemo ? 'DEMO · ' : ''}
          {status.toUpperCase()}
        </p>
      </div>
      <p className="mb-3 text-xs text-slate-400">
        {lastUpdated
          ? `Last updated at ${new Date(lastUpdated).toLocaleTimeString()}`
          : isDemo
            ? 'Waiting for the first simulated delivery'
            : 'No deliveries recorded yet'}
      </p>
      {isPending ? <p role="status">Loading ball history…</p> : null}
      {isError ? (
        <div role="alert">
          <p>Unable to load ball history.</p>
          <button className="mt-2 text-emerald-300 underline" onClick={onRetry}>
            Try again
          </button>
        </div>
      ) : null}
      {!isPending && !isError && balls.length === 0 ? <p>No deliveries recorded yet.</p> : null}
      {balls.length > 0 ? (
        <ol className="space-y-2">
          {recentBalls.map((ball) => (
            <li
              key={ball.id}
              className="rounded-lg border border-slate-800 bg-slate-900/40 px-4 py-3"
            >
              <div className="flex items-start justify-between gap-3">
                <span className="text-sm font-medium text-slate-100">{deliveryLabel(ball)}</span>
                <span className="text-xs text-slate-400">#{ball.seq}</span>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                {ball.batter_name} · {ball.bowler_name}
              </p>
              {ball.commentary ? (
                <p className="mt-1 text-sm text-slate-300">{ball.commentary}</p>
              ) : null}
              {ball.ai_commentary_status === 'pending' ||
              ball.ai_commentary_status === 'generating' ? (
                <p className="mt-2 text-xs text-slate-400" role="status">
                  AI commentary is being generated…
                </p>
              ) : null}
              {ball.ai_commentary_status === 'complete' && ball.ai_commentary ? (
                <p className="mt-2 text-sm text-emerald-200">
                  <span className="font-medium">AI commentary: </span>
                  {ball.ai_commentary}
                </p>
              ) : null}
              {ball.ai_commentary_status === 'failed' ? (
                <p className="mt-2 text-xs text-slate-500">AI commentary unavailable.</p>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
    </section>
  );
});
