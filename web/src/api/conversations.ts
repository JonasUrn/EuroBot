import { apiClient } from './client';
import type {
  Conversation,
  ConversationUpdateRequest,
  ConversationListResponse,
  ConversationScope,
  ConversationStatus,
} from '@/types';

export const conversationsApi = {
  create: (enterprise_id: string) =>
    apiClient<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ enterprise_id }),
    }),

  list: () => apiClient<ConversationListResponse>('/conversations'),

  listOrg: (
    page: number,
    pageSize: number,
    status?: ConversationStatus,
    scope?: ConversationScope
  ) => {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    if (status) params.set('status', status);
    if (scope) params.set('scope', scope);
    return apiClient<ConversationListResponse>(
      `/conversations/organization?${params.toString()}`
    );
  },

  listStates: () => apiClient<ConversationStatus[]>('/conversations/states'),

  get: (id: string) => apiClient<Conversation>(`/conversations/${id}`),

  update: (id: string, data: ConversationUpdateRequest) =>
    apiClient<Conversation>(`/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  delete: (id: string) =>
    apiClient<void>(`/conversations/${id}`, { method: 'DELETE' }),

  assign: (id: string) =>
    apiClient<Conversation>(`/conversations/${id}/assign`, { method: 'POST' }),

  unassign: (id: string) =>
    apiClient<Conversation>(`/conversations/${id}/unassign`, {
      method: 'POST',
    }),

  close: (id: string) =>
    apiClient<Conversation>(`/conversations/${id}/close`, { method: 'POST' }),

  open: (id: string) =>
    apiClient<Conversation>(`/conversations/${id}/open`, { method: 'POST' }),

  /**
   * Change the assistant's reply language for this conversation. Owner-only
   * server-side, and rejected with 400 if the code is not one the org has
   * enabled.
   */
  setLanguage: (id: string, language: string) =>
    apiClient<Conversation>(`/conversations/${id}/language`, {
      method: 'PATCH',
      body: JSON.stringify({ language }),
    }),
};
