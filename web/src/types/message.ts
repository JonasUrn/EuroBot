export type MessageRole = 'user' | 'assistant' | 'employee';
export type ResponseType = 'answered' | 'neutral' | 'not_answered' | null;
export type AnswerType =
  | 'answer'
  | 'handoff_proposal'
  | 'fallback_notice'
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
