import { apiClient } from './client';

/**
 * Mirrors `OrgSettingsResponse` in
 * `api/app/api/enterprise_settings/models.py`. It had drifted — `logo` and all
 * three `allow_*_reference_docs` fields existed server-side and were missing
 * here — so it is brought back into line alongside the language fields.
 *
 * Language codes are BCP-47 (`en`, `lt`), validated server-side against the
 * registry; see `src/lib/languages.ts` for the client-side mirror.
 */
/**
 * `human_handoff` proposes a person when the assistant cannot answer -- the
 * only behaviour that existed before. `ai_only` sends the org's own fallback
 * message instead, for organisations that do not staff a support desk and
 * whose visitors were previously offered a person who would never arrive.
 */
export type EscalationMode = 'human_handoff' | 'ai_only';

export interface OrgSettings {
  id: string;
  enterprise_id: string;
  title: string;
  logo: string | null;
  default_language: string;
  enabled_languages: string[];
  escalation_mode: EscalationMode;
  /** Keyed by BCP-47 code. Required for every enabled language in ai_only. */
  fallback_messages: Record<string, string>;
  plan_type: 'trial';
  usage_embedding_cost: number;
  usage_reply_cost: number;
  storage_used_bytes: number;
  privacy_accepted_at: string | null;
  privacy_version: string | null;
  allowed_origins: string[];
  allow_anonymous_reference_docs: boolean;
  allow_logged_in_reference_docs: boolean;
  allow_reference_highlights: boolean;
}

export interface OrgSettingsPublic {
  enterprise_id: string;
  title: string;
  logo?: string | null;
  /** BCP-47 code. Seeds a new conversation's language. */
  default_language: string;
  /** The widget renders a language picker only when this has 2+ entries. */
  enabled_languages: string[];
  /**
   * The widget needs this to know whether to show any human affordance. The
   * fallback messages themselves are not public -- they arrive as ordinary
   * assistant messages when they are actually needed.
   */
  escalation_mode: EscalationMode;
}

export interface OrgSettingsLanguagePatch {
  default_language?: string;
  enabled_languages?: string[];
  escalation_mode?: EscalationMode;
  fallback_messages?: Record<string, string>;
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

/**
 * Read from live server config, not restated here, so the numbers a customer
 * copies into their own privacy policy cannot drift from the TTL indexes that
 * enforce them.
 */
export interface PrivacyPosture {
  policy_version: string;
  retention_messages_days: number;
  retention_conversations_days: number;
  retention_notifications_days: number;
  retention_pii_token_map_hours: number;
  pii_masking_enabled: boolean;
  model_provider: string;
  embedding_provider: string;
  ai_marking_method: string;
}

export const orgSettingsApi = {
  get: () => apiClient<OrgSettings>('/org-settings'),

  getPrivacyPosture: () =>
    apiClient<PrivacyPosture>('/org-settings/privacy-posture'),

  updateTitle: (title: string) =>
    apiClient<OrgSettings>('/org-settings', {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),

  /**
   * Sent together whenever both change, so the server can check the
   * default-is-enabled invariant against the intended end state rather than
   * against a half-applied one.
   */
  updateLanguages: (patch: OrgSettingsLanguagePatch) =>
    apiClient<OrgSettings>('/org-settings', {
      method: 'PATCH',
      body: JSON.stringify(patch),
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
