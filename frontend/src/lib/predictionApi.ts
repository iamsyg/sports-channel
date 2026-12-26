import { apiClient } from './apiClient';
import type { PredictionCreate, PredictionResponse, PredictionWindow } from '../types/prediction';

export function fetchPredictionWindow(
  matchId: string,
  cycleNumber: number,
  innings: number,
  over: number,
) {
  return apiClient.get<PredictionWindow>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions/window`,
    { query: { cycle_number: cycleNumber, innings, over }, skipAuth: true },
  );
}

export function submitPrediction(matchId: string, prediction: PredictionCreate) {
  return apiClient.post<PredictionResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions`,
    prediction,
  );
}
