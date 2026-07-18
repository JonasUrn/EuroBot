import { apiClient } from './client';
import type {
  AuthResponse,
  CustomerRegisterRequest,
  ForgotPasswordRequest,
  LoginRequest,
  PasswordChangeRequest,
  RegisterRequest,
} from '@/types';

export const authApi = {
  login: (data: LoginRequest) =>
    apiClient<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  register: (data: RegisterRequest) =>
    apiClient<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  registerCustomer: (data: CustomerRegisterRequest) =>
    apiClient<AuthResponse>('/auth/register/customer', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  forgotPassword: (data: ForgotPasswordRequest) =>
    apiClient<void>('/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  resetPassword: (data: PasswordChangeRequest) =>
    apiClient<void>('/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  acceptInvite: (data: PasswordChangeRequest) =>
    apiClient<void>('/auth/accept-invite', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
      skipRedirectOn401: true,
    }),

  createAnonymous: (enterprise_id: string) =>
    apiClient<AuthResponse>('/auth/anonymous', {
      method: 'POST',
      body: JSON.stringify({ enterprise_id }),
      skipAuth: true,
      skipRedirectOn401: true,
    }),
};
