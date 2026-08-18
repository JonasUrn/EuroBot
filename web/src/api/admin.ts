import { ApiError, getApiBaseUrl } from './client';
import type {
  AdminAuthResponse,
  AdminLoginRequest,
  CascadeDeleteResponse,
  CreateSignupCodeRequest,
  EnterpriseDetail,
  EnterpriseSummary,
  SignupCode,
  SignupCodeStatus,
  SignupCodeWithRaw,
} from '@/types';

export const ADMIN_TOKEN_KEY = 'admin_access_token';

/**
 * Whether breach alerts can reach a human. Never carries the webhook URL —
 * it is a credential, and anyone holding it can post into the channel.
 */
export interface AlertingStatus {
  configured: boolean;
  channel: string;
  cooldown_seconds: number;
  thresholds: Record<string, number>;
  working_hours: string;
  timezone: string;
}

export interface AlertTestResult {
  delivered: boolean;
  detail: string;
}

interface AdminFetchOptions extends RequestInit {
  timeout?: number;
  skipAuth?: boolean;
}

function parseAdminError(responseText: string, status: number): string {
  if (!responseText) return `API error: ${status}`;
  try {
    const parsed = JSON.parse(responseText) as {
      detail?: string | { msg?: string }[];
    };
    if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
      return parsed.detail;
    }
    if (Array.isArray(parsed.detail) && parsed.detail.length > 0) {
      const msg = parsed.detail
        .map((item) => item?.msg)
        .filter(
          (item): item is string => typeof item === 'string' && item.length > 0
        )
        .join(', ');
      if (msg) return msg;
    }
  } catch {
    // fall through
  }
  return responseText;
}

function getAdminAuthHeader(): Record<string, string> {
  if (typeof window === 'undefined') return {};
  const token = localStorage.getItem(ADMIN_TOKEN_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function adminFetch<T>(
  endpoint: string,
  options: AdminFetchOptions = {}
): Promise<T> {
  const { timeout = 30000, skipAuth = false, ...fetchOptions } = options;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(`${getApiBaseUrl()}/admin${endpoint}`, {
      ...fetchOptions,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(skipAuth ? {} : getAdminAuthHeader()),
        ...fetchOptions.headers,
      },
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new ApiError(
        response.status,
        parseAdminError(errorText, response.status)
      );
    }

    const text = await response.text();
    if (!text) {
      return undefined as T;
    }
    return JSON.parse(text) as T;
  } finally {
    clearTimeout(timeoutId);
  }
}

export const adminApi = {
  login: (data: AdminLoginRequest) =>
    adminFetch<AdminAuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
      skipAuth: true,
    }),

  listEnterprises: () => adminFetch<EnterpriseSummary[]>('/enterprises'),

  getEnterprise: (id: string) =>
    adminFetch<EnterpriseDetail>(`/enterprises/${id}`),

  deleteEnterprise: (id: string) =>
    adminFetch<CascadeDeleteResponse>(`/enterprises/${id}`, {
      method: 'DELETE',
    }),

  createSignupCode: (data: CreateSignupCodeRequest) =>
    adminFetch<SignupCodeWithRaw>('/signup-codes', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  listSignupCodes: (status: SignupCodeStatus = 'all') =>
    adminFetch<SignupCode[]>(`/signup-codes?status=${status}`),

  revokeSignupCode: (id: string) =>
    adminFetch<void>(`/signup-codes/${id}`, { method: 'DELETE' }),

  // Task E1. Deployment-level, so platform-admin rather than tenant-owner: the
  // webhook alerts the EuroBot operations team, and a tenant owner has no way
  // to act on it.
  getAlertingStatus: () => adminFetch<AlertingStatus>('/security/alerting'),

  sendTestAlert: () =>
    adminFetch<AlertTestResult>('/security/alerting/test', { method: 'POST' }),
};
