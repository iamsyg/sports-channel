import type { BallEvent } from '../types/ball';

export function AICommentaryPanel({
  balls,
  isPaused,
}: {
  balls: BallEvent[];
  isPaused: boolean;
}) {
  const completed = balls
    .filter((ball) => ball.ai_commentary_status === 'complete' && ball.ai_commentary)
    .slice(-5)
    .reverse();
  const hasPending = balls.some(
    (ball) => ball.ai_commentary_status === 'pending' || ball.ai_commentary_status === 'generating',
  );
  const hasFailed = balls.some((ball) => ball.ai_commentary_status === 'failed');

  return (
    <section
      className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5"
      aria-labelledby="ai-commentary-heading"
    >
      <h2 id="ai-commentary-heading" className="text-lg font-semibold text-slate-50">
        AI commentary
      </h2>
      {completed.length > 0 ? (
        <ol className="mt-3 space-y-3">
          {completed.map((ball) => (
            <li key={ball.id} className="text-sm text-emerald-100">
              <span className="mr-2 text-xs text-slate-400">Ball #{ball.seq}</span>
              {ball.ai_commentary}
            </li>
          ))}
        </ol>
      ) : hasPending ? (
        <p className="mt-2 text-sm text-slate-400" role="status">
          Commentary is being generated for the latest delivery…
        </p>
      ) : hasFailed ? (
        <p className="mt-2 text-sm text-amber-200">
          Commentary is unavailable because the provider request failed.
          {isPaused ? ' The demo is paused; an admin can resume it when the provider is available.' : ''}
        </p>
      ) : (
        <p className="mt-2 text-sm text-slate-400">Commentary will appear here after a delivery.</p>
      )}
    </section>
  );
}
