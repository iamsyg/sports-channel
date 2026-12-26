import { apiClient } from './apiClient';
import type { PredictionCreate, PredictionResponse } from '../types/prediction';

export function submitPrediction(matchId: string, prediction: PredictionCreate) {
  return apiClient.post<PredictionResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions`,
    prediction,
  );
}
