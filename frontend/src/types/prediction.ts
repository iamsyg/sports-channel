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
  created_at: string;
}

export interface PredictionWindow {
  cycle_number: number;
  innings: number;
  over: number;
  is_open: boolean;
  reason: string | null;
}
