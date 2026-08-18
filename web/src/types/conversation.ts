export type ConversationStatus = 'bot' | 'open' | 'employee' | 'closed';

/**
 * Assignment scope for the org inbox. `all` is admin/owner only — the API
 * rejects it for employees.
 */
export type ConversationScope = 'mine' | 'mine_or_unassigned' | 'all';

export interface Conversation {
  id: string;
  user_id: string;
  enterprise_id: string;
  title: string | null;
  status: ConversationStatus;
  /**
   * BCP-47 code the assistant replies in. Seeded from the org default at
   * creation and changed by the visitor's picker. Present on every
   * conversation the inbox renders, so staff see the customer's choice with
   * no extra call.
   */
  language: string;
  created_at: string;
  updated_at: string;
  last_user_message_at?: string | null;
  creator_email?: string;
  assigned_employee_id?: string | null;
  assigned_employee_email?: string | null;
  last_message_preview?: string | null;
  last_message_at?: string | null;
}

export interface ConversationUpdateRequest {
  title?: string | null;
  status?: ConversationStatus | null;
}

export interface ConversationListResponse {
  conversations: Conversation[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}
