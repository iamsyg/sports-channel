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
  const failedBalls = balls.filter((ball) => ball.ai_commentary_status === 'failed');
  const latestFailed = failedBalls[failedBalls.length - 1];
  const latestFailedDetail = latestFailed?.ai_commentary_error
    ? latestFailed.ai_commentary_error_status_code &&
      !latestFailed.ai_commentary_error.includes(
        `HTTP ${latestFailed.ai_commentary_error_status_code}`,
      )
      ? `${latestFailed.ai_commentary_error} (HTTP ${latestFailed.ai_commentary_error_status_code})`
      : latestFailed.ai_commentary_error
    : latestFailed?.ai_commentary_error_status_code
      ? `Provider request failed (HTTP ${latestFailed.ai_commentary_error_status_code})`
      : null;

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
      ) : latestFailed ? (
        <p className="mt-2 text-sm text-amber-200" role="alert">
          {latestFailedDetail
            ? `Commentary failed: ${latestFailedDetail}`
            : 'Commentary is unavailable because the provider request failed.'}
          {isPaused ? ' The demo is paused; an admin can resume it when the provider is available.' : ''}
        </p>
      ) : (
        <p className="mt-2 text-sm text-slate-400">Commentary will appear here after a delivery.</p>
      )}
      {completed.length > 0 && latestFailed && latestFailed.seq > completed[0].seq ? (
        <p className="mt-3 text-sm text-amber-200" role="alert">
          {latestFailedDetail
            ? `Latest commentary failed (Ball #${latestFailed.seq}): ${latestFailedDetail}`
            : `Latest commentary failed (Ball #${latestFailed.seq}).`}
          {isPaused ? ' The demo is paused; an admin can resume it when the provider is available.' : ''}
        </p>
      ) : null}
    </section>
  );
}
