import { apiClient } from './apiClient';
import type {
  LeaderboardResponse,
  PredictionCreate,
  PredictionResponse,
  PredictionWindow,
} from '../types/prediction';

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

export function fetchLeaderboard(matchId: string) {
  return apiClient.get<LeaderboardResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/leaderboard`,
    { skipAuth: true },
  );
}

export function fetchMyPredictions(matchId: string) {
  return apiClient.get<PredictionResponse[]>(
    `/api/matches/${encodeURIComponent(matchId)}/predictions/me`,
  );
}
