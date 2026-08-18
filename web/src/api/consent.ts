import { apiClient } from './client';

/**
 * The consents that genuinely run on consent.
 *
 * Core chat is not one of them: it runs on legitimate interest / contract,
 * and is covered by the Art. 13 notice in the widget rather than a gate.
 * What needs consent is storage that outlives the session.
 */
export type ConsentType = 'chat_history_persistence';

export interface ConsentRecord {
  id: string;
  consent_type: ConsentType;
  policy_version: string;
  consent_given_at: string;
  withdrawn_at: string | null;
}

export const consentApi = {
  list: () => apiClient<ConsentRecord[]>('/consent'),

  give: (consentType: ConsentType) =>
    apiClient<ConsentRecord>('/consent', {
      method: 'POST',
      body: JSON.stringify({ consent_type: consentType }),
    }),

  withdraw: (consentType: ConsentType) =>
    apiClient<void>(`/consent/${consentType}`, { method: 'DELETE' }),
};
