export type PredictionBucket = '0-5' | '6-10' | '11+';

export interface PredictionCreate {
  innings: number;
  over: number;
  bucket: PredictionBucket;
}

export interface PredictionResponse extends PredictionCreate {
  id: string;
  match_id: string;
  created_at: string;
}
