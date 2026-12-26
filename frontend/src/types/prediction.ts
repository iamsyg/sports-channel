export type PredictionBucket = '0-5' | '6-10' | '11+';

export interface PredictionCreate {
  cycle_number: number;
  innings: number;
  over: number;
  bucket: PredictionBucket;
}

export interface PredictionResponse extends PredictionCreate {
  id: string;
  match_id: string;
  actual_runs: number | null;
  actual_bucket: PredictionBucket | null;
  points: number | null;
  scored_at: string | null;
  created_at: string;
}

export interface PredictionWindow {
  cycle_number: number;
  innings: number;
  over: number;
  is_open: boolean;
  reason: string | null;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  fan_name: string;
  points: number;
  prediction_count: number;
  scored_count: number;
  correct_count: number;
}

export interface LeaderboardResponse {
  match_id: string;
  entries: LeaderboardEntry[];
}
