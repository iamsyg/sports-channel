export interface InningsScore {
  cycle_number: number;
  innings_number: number;
  batting_team: string;
  runs: number;
  batter_runs: number;
  extras: number;
  wickets: number;
  legal_balls: number;
  recorded_deliveries: number;
  overs: string;
  run_rate: number;
  is_completed: boolean;
}

export interface ScoreboardResponse {
  match_id: string;
  current_cycle_number: number;
  current_innings_number: number | null;
  innings: InningsScore[];
}
