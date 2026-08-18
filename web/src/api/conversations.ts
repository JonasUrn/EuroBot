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
   * Admin-only. Give an unassigned open ticket to a specific agent.
   *
   * The endpoint existed and was thoroughly tested server-side, and had no
   * client at all — it was unreachable from the product.
   */
  assignTo: (id: string, employeeId: string) =>
    apiClient<Conversation>(`/conversations/${id}/assign-to`, {
      method: 'POST',
      body: JSON.stringify({ employee_id: employeeId }),
    }),

  /**
   * Admin-only. Move an already-assigned ticket to another agent.
   *
   * Distinct from `assignTo`, which only works on an unassigned ticket. Before
   * this there was no reassign path at all: `assign` demanded `status=open`
   * and `unassign` demanded you be the assignee, so a ticket held by someone
   * who had gone home was stuck.
   */
  reassign: (id: string, employeeId: string) =>
    apiClient<Conversation>(`/conversations/${id}/reassign`, {
      method: 'POST',
      body: JSON.stringify({ employee_id: employeeId }),
    }),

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
