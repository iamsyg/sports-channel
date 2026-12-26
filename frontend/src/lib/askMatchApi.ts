import { apiClient } from './apiClient';
import type { AskMatchAnswerResponse, AskMatchDataResponse } from '../types/askMatch';

export function askMatchData(matchId: string, question: string): Promise<AskMatchDataResponse> {
  return apiClient.post<AskMatchDataResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/ask/data`,
    { question },
    { skipAuth: true },
  );
}

export function askMatchQuestion(
  matchId: string,
  question: string,
): Promise<AskMatchAnswerResponse> {
  return apiClient.post<AskMatchAnswerResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/ask`,
    { question },
    { skipAuth: true },
  );
}
