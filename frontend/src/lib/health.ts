import { apiClient } from './apiClient';

export interface HealthResponse {
  status: 'ok';
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiClient.get<HealthResponse>('/api/health');
}
