import type { ScoreboardResponse } from '../types/scoreboard';

export const DEMO_MATCH_ID = '7239fc88-f13e-4c2e-9c42-994843ae5001';

export const demoScoreboardPreview: ScoreboardResponse = {
  match_id: DEMO_MATCH_ID,
  innings: [
    {
      innings_number: 1,
      batting_team: 'Krikbuzz Warriors',
      runs: 126,
      batter_runs: 113,
      extras: 13,
      wickets: 3,
      legal_balls: 86,
      recorded_deliveries: 90,
      overs: '14.2',
      run_rate: 8.79,
      is_completed: false,
    },
  ],
};
