import { apiClient } from './apiClient';
import type { AuthResponse, SignupRequest } from '../types/auth';

export function signupUser(payload: SignupRequest): Promise<AuthResponse> {
  return apiClient.post<AuthResponse>('/api/auth/signup', payload);
}
