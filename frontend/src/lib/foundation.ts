import { apiClient } from './apiClient';

export interface FoundationPingResponse {
  status: string;
  service: string;
  environment: string;
  temporary: boolean;
}

export function fetchFoundationPing(): Promise<FoundationPingResponse> {
  return apiClient.get<FoundationPingResponse>('/api/v1/foundation-ping');
}
