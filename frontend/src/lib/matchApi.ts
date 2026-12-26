import { apiClient } from './apiClient';
import type { MatchSummary } from '../types/match';

export function fetchMatches(): Promise<MatchSummary[]> {
  return apiClient.get<MatchSummary[]>('/api/matches', { skipAuth: true });
}

export function fetchMatch(id: string): Promise<MatchSummary> {
  return apiClient.get<MatchSummary>(`/api/matches/${encodeURIComponent(id)}`, { skipAuth: true });
}

export function setMatchPaused(id: string, paused: boolean): Promise<MatchSummary> {
  return apiClient.patch<MatchSummary>(`/api/matches/${encodeURIComponent(id)}/pause`, { paused });
}
