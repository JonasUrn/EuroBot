import { apiClient } from './client';

export interface OrgSettings {
  id: string;
  enterprise_id: string;
  title: string;
  plan_type: 'trial';
  usage_embedding_cost: number;
  usage_reply_cost: number;
  storage_used_bytes: number;
  privacy_accepted_at: string | null;
  privacy_version: string | null;
  allowed_origins: string[];
}

export interface OrgSettingsPublic {
  enterprise_id: string;
  title: string;
  logo?: string | null;
  default_language: 'english' | 'lithuanian';
}

export interface UsageSummary {
  plan_type: 'trial';
  usage_embedding_cost: number;
  usage_reply_cost: number;
  total_cost: number;
  embedding_limit: number;
  reply_limit: number;
  storage_used_bytes: number;
  storage_limit_bytes: number | null;
  is_embedding_limit_reached: boolean;
  is_reply_limit_reached: boolean;
  is_storage_limit_reached: boolean;
  contact_email: string;
}

export const orgSettingsApi = {
  get: () => apiClient<OrgSettings>('/org-settings'),

  updateTitle: (title: string) =>
    apiClient<OrgSettings>('/org-settings', {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),

  listPublic: () =>
    apiClient<OrgSettingsPublic[]>('/org-settings/public', { skipAuth: true }),

  getUsage: () => apiClient<UsageSummary>('/org-settings/usage'),

  setWidgetOrigins: (origins: string[]) =>
    apiClient<OrgSettings>('/org-settings/widget-origins', {
      method: 'PUT',
      body: JSON.stringify({ origins }),
    }),
};
