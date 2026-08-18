import { apiClient } from './client';

/**
 * Client for `api/app/api/notifications/`, which was complete server-side and
 * had **zero consumers**: `new_ticket` fans out to all staff on escalation,
 * `assigned` goes to the assignee, `new_message` goes to the assignee on a
 * customer reply, and all three were persisted and broadcast on the enterprise
 * WebSocket with nothing listening.
 *
 * Meanwhile the dashboard polled `status=open` every 60 seconds to render a
 * "waiting" badge. That poll is gone: the socket already carries the event.
 */

export type NotificationType = 'new_ticket' | 'new_message' | 'assigned';

export interface Notification {
  id: string;
  user_id: string;
  enterprise_id: string;
  type: NotificationType;
  conversation_id: string;
  preview_text: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: Notification[];
  total: number;
  unread_count: number;
}

export const notificationsApi = {
  list: (page = 1, pageSize = 50) =>
    apiClient<NotificationListResponse>(
      `/notifications?page=${page}&page_size=${pageSize}`
    ),

  markAllRead: () =>
    apiClient<void>('/notifications/read-all', { method: 'POST' }),

  clearAll: () => apiClient<void>('/notifications', { method: 'DELETE' }),
};
