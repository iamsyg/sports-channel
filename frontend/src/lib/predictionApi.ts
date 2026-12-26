import { apiClient } from './apiClient';
import type { PredictionCreate, PredictionResponse, PredictionWindow } from '../types/prediction';

export function fetchPredictionWindow(matchId: string) {
  return apiClient.get<PredictionWindow>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions/window`,
    { skipAuth: true },
  );
}

export function submitPrediction(matchId: string, prediction: PredictionCreate) {
  return apiClient.post<PredictionResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions`,
    prediction,
  );
}
