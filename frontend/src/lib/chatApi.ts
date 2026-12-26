import { apiClient } from './apiClient';
import type { ChatMessage, ChatMessageCreate } from '../types/chat';

export function fetchChatHistory(matchId: string) {
  return apiClient.get<ChatMessage[]>(`/api/matches/${encodeURIComponent(matchId)}/chat`, {
    skipAuth: true,
    query: { limit: 50 },
  });
}

export function sendChatMessage(matchId: string, payload: ChatMessageCreate) {
  return apiClient.post<ChatMessage>(`/api/matches/${encodeURIComponent(matchId)}/chat`, payload);
}
