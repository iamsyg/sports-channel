import { apiClient } from './apiClient';
import type { AuthResponse, AuthUser, LoginRequest, SignupRequest } from '../types/auth';

export function signupUser(payload: SignupRequest): Promise<AuthResponse> {
  return apiClient.post<AuthResponse>('/api/auth/signup', payload, { skipAuth: true });
}

export function loginUser(payload: LoginRequest): Promise<AuthResponse> {
  return apiClient.post<AuthResponse>('/api/auth/login', payload, { skipAuth: true });
}

export function fetchCurrentUser(): Promise<AuthUser> {
  return apiClient.get<AuthUser>('/api/auth/me');
}
