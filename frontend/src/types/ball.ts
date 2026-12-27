export interface BallEvent {
  id: string;
  match_id: string;
  innings_id: string;
  cycle_number: number;
  innings_number: number;
  batting_team: string;
  seq: number;
  over_number: number;
  ball_in_over: number;
  runs_off_bat: number;
  extra_runs: number;
  extra_type: 'wide' | 'no_ball' | 'bye' | 'leg_bye' | null;
  is_legal: boolean;
  is_wicket: boolean;
  wicket_type: string | null;
  batter_name: string;
  bowler_name: string;
  commentary: string | null;
  ai_commentary?: string | null;
  ai_commentary_status?: 'pending' | 'generating' | 'complete' | 'failed' | null;
  ai_commentary_error?: string | null;
  ai_commentary_error_status_code?: number | null;
  created_at: string;
}

export interface BallHistoryResponse {
  balls: BallEvent[];
}
