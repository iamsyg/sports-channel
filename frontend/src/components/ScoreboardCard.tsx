import { memo } from 'react';
import type { InningsScore } from '../types/scoreboard';

export const ScoreboardCard = memo(function ScoreboardCard({
  innings,
  isCurrent = false,
}: {
  innings: InningsScore;
  isCurrent?: boolean;
}) {
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <p className="text-xs font-semibold uppercase tracking-wide text-emerald-300">
        Cycle {innings.cycle_number} · Innings {innings.innings_number} · {innings.batting_team}
        {isCurrent ? ' · Current' : ''}
      </p>
      <p className="mt-2 text-3xl font-bold tracking-tight text-slate-50">
        {innings.runs}/{innings.wickets}
      </p>
      <dl className="mt-3 flex gap-5 text-sm text-slate-300">
        <div>
          <dt className="text-xs text-slate-400">Overs</dt>
          <dd>{innings.overs}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-400">Run rate</dt>
          <dd>{innings.run_rate.toFixed(2)}</dd>
        </div>
      </dl>
    </article>
  );
});
