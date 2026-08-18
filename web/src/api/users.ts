import { apiClient } from './client';
import type { OrgUser, CreateUserRequest } from '@/types';

export interface ExportedMessage {
  role: string;
  content: string;
  created_at: string;
  ai_generated: boolean;
}

export interface ExportedConversation {
  id: string;
  title: string | null;
  status: string;
  mode: string;
  created_at: string;
  messages: ExportedMessage[];
}

export interface DataExport {
  generated_at: string;
  policy_version: string;
  profile: Record<string, unknown>;
  conversations: ExportedConversation[];
  consents: Record<string, unknown>[];
  notifications: Record<string, unknown>[];
}

export interface ErasureTokenResponse {
  confirmation_token: string;
  expires_at: string;
}

/**
 * GDPR Art. 15/17/20 for the signed-in identity.
 *
 * Erasure is two calls on purpose: these endpoints are reachable with an
 * anonymous widget token held in browser storage, and a single captured token
 * should not be enough to irreversibly destroy someone's data.
 */
export const dataRightsApi = {
  export: () => apiClient<DataExport>('/users/me/export'),

  requestErasureToken: () =>
    apiClient<ErasureTokenResponse>('/users/me/data/erasure-token', {
      method: 'POST',
    }),

  erase: (confirmationToken: string) =>
    apiClient<{ deleted: Record<string, number> }>('/users/me/data', {
      method: 'DELETE',
      body: JSON.stringify({ confirmation_token: confirmationToken }),
    }),
};

export const usersApi = {
  listByOrg: (enterpriseId: string) =>
    apiClient<OrgUser[]>(`/users/organization/${enterpriseId}`),

  create: (data: CreateUserRequest) =>
    apiClient<OrgUser>('/users', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  delete: (userId: string) =>
    apiClient<void>(`/users/${userId}`, { method: 'DELETE' }),
};
