import { apiClient } from './apiClient';
import type { SimulationStatusResponse } from '../types/simulation';

export function requestSimulation(matchId: string): Promise<SimulationStatusResponse> {
  return apiClient.post<SimulationStatusResponse>(
    `/api/matches/${encodeURIComponent(matchId)}/simulate`,
  );
}
