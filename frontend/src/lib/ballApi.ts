import { apiClient } from './apiClient';
import type { BallHistoryResponse } from '../types/ball';

export function fetchBallHistory(matchId: string, since = 0): Promise<BallHistoryResponse> {
  return apiClient.get<BallHistoryResponse>(`/api/matches/${encodeURIComponent(matchId)}/balls`, {
    query: { since },
    skipAuth: true,
  });
}
