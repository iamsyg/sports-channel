import { apiClient } from './apiClient';
import type { AskMatchDataResponse } from '../types/askMatch';

export function askMatchData(matchId: string, question: string): Promise<AskMatchDataResponse> {
  return apiClient.post<AskMatchDataResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/ask/data`,
    { question },
    { skipAuth: true },
  );
}
