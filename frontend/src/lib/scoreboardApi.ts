import { apiClient } from './apiClient';
import type { ScoreboardResponse } from '../types/scoreboard';

export function fetchScoreboard(matchId: string): Promise<ScoreboardResponse> {
  return apiClient.get<ScoreboardResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/scoreboard`,
    { skipAuth: true },
  );
}
