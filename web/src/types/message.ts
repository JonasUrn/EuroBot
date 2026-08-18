export type MessageRole = 'user' | 'assistant' | 'employee';
export type ResponseType = 'answered' | 'neutral' | 'not_answered' | null;
/**
 * `data_export_offer` and `data_erasure_offer` are directives emitted by the
 * in-chat rights commands (/mydata, /deletemydata). They carry no data
 * themselves -- the client acts on one by calling the authenticated
 * /users/me endpoints.
 */
export type AnswerType =
  | 'answer'
  | 'handoff_proposal'
  | 'data_export_offer'
  | 'data_erasure_offer'
  | null;

export interface ChatMessage {
  id: string;
  conversation_id: string;
  enterprise_id: string;
  role: MessageRole;
  content: string;
  response_type: ResponseType;
  answer_type?: AnswerType | null;
  total_tokens: number | null;
  created_at: string;
}

export interface ChatMessageCreateRequest {
  content: string;
}

export interface ChatHistoryResponse {
  messages: ChatMessage[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export interface StreamingChunk {
  content?: string;
  done: boolean;
  error?: string;
  response_type?: ResponseType;
  answer_type?: AnswerType | null;
  total_tokens?: number | null;
}
