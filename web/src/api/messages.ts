import { apiClient, getApiBaseUrl, readAuthToken } from './client';
import { createSSEStream } from '@/lib/sse';
import type {
  ChatMessage,
  ChatMessageCreateRequest,
  ChatHistoryResponse,
  StreamingChunk,
} from '@/types';

function getAuthHeader(): Record<string, string> {
  const token = readAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const messagesApi = {
  getHistory: (conversationId: string) =>
    apiClient<ChatHistoryResponse>(`/conversations/${conversationId}/messages`),

  send: (
    conversationId: string,
    data: ChatMessageCreateRequest,
    onChunk: (chunk: StreamingChunk) => void,
    onError: (error: Error) => void,
    onComplete: () => void
  ) => {
    return createSSEStream<StreamingChunk>({
      url: `${getApiBaseUrl()}/conversations/${conversationId}/messages`,
      method: 'POST',
      body: data,
      headers: getAuthHeader(),
      onMessage: onChunk,
      onError,
      onComplete,
    });
  },

  sendEmployeeMessage: (
    conversationId: string,
    data: ChatMessageCreateRequest
  ) =>
    apiClient<ChatMessage>(
      `/conversations/${conversationId}/messages/employee`,
      {
        method: 'POST',
        body: JSON.stringify(data),
      }
    ),
};
