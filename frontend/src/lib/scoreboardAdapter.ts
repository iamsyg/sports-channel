import type { BallEvent } from '../types/ball';
import type { InningsScore, ScoreboardResponse } from '../types/scoreboard';

export function adaptBallHistoryToScoreboard(
  matchId: string,
  inningsNumber: number,
  oversPerInnings: number,
  balls: BallEvent[],
): ScoreboardResponse {
  const inningsBalls = balls
    .filter((ball) => ball.innings_number === inningsNumber)
    .sort((first, second) => first.seq - second.seq);
  const batterRuns = inningsBalls.reduce((total, ball) => total + ball.runs_off_bat, 0);
  const extras = inningsBalls.reduce((total, ball) => total + ball.extra_runs, 0);
  const legalBalls = inningsBalls.filter((ball) => ball.is_legal).length;
  const wickets = inningsBalls.filter((ball) => ball.is_wicket).length;
  const summary: InningsScore = {
    innings_number: inningsNumber,
    batting_team: inningsBalls[0]?.batting_team ?? '',
    runs: batterRuns + extras,
    batter_runs: batterRuns,
    extras,
    wickets,
    legal_balls: legalBalls,
    recorded_deliveries: inningsBalls.length,
    overs: `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`,
    run_rate: legalBalls ? Number((((batterRuns + extras) * 6) / legalBalls).toFixed(2)) : 0,
    is_completed: wickets >= 10 || legalBalls >= oversPerInnings * 6,
  };

  return { match_id: matchId, innings: [summary] };
}
