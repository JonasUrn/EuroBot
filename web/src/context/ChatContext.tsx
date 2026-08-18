'use client';

import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  useMemo,
  type ReactNode,
} from 'react';
import { useConversations } from '@/hooks/useConversations';
import { useMessages } from '@/hooks/useMessages';
import { useSendMessage } from '@/hooks/useSendMessage';
import { conversationsApi, orgSettingsApi } from '@/api';
import type { Conversation, ChatMessage } from '@/types';
import type { OrgSettingsPublic } from '@/api';

interface ChatContextValue {
  // Conversations
  conversations: Conversation[];
  conversationsLoading: boolean;
  conversationsError: Error | null;
  activeConversationId: string | null;
  activeConversation: Conversation | null;
  setActiveConversationId: (id: string | null) => void;
  createConversation: (enterprise_id: string) => Promise<Conversation | null>;
  deleteConversation: (id: string) => Promise<void>;
  orgCache: Map<string, OrgSettingsPublic>;
  refreshOrgCache: () => Promise<void>;

  // Messages
  messages: ChatMessage[];
  messagesLoading: boolean;
  messagesError: Error | null;
  refreshMessages: () => Promise<void>;

  // Streaming
  isStreaming: boolean;
  streamingContent: string;
  sendMessage: (content: string) => Promise<void>;
  cancelStream: () => void;

  // Handoff
  showHandoffModal: boolean;
  acceptHandoff: () => Promise<void>;
  rejectHandoff: () => void;
  requestHuman: (conversationId: string) => Promise<void>;

  refreshActiveConversation: () => Promise<void>;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);
  const [streamingContent, setStreamingContent] = useState('');
  const [handoffProposals, setHandoffProposals] = useState<
    Record<string, true>
  >({});
  const [orgCache, setOrgCache] = useState<Map<string, OrgSettingsPublic>>(
    new Map()
  );

  const refreshOrgCache = useCallback(async () => {
    const orgs = await orgSettingsApi.listPublic();
    setOrgCache(new Map(orgs.map((o) => [o.enterprise_id, o])));
  }, []);

  useEffect(() => {
    refreshOrgCache().catch(() => {});
  }, [refreshOrgCache]);

  const {
    conversations,
    isLoading: conversationsLoading,
    error: conversationsError,
    createConversation: createConv,
    deleteConversation: deleteConv,
    refreshConversation,
  } = useConversations();

  const {
    messages,
    isLoading: messagesLoading,
    error: messagesError,
    addMessage,
    updateLastMessage,
    removeLastMessage,
    refetchSilent: refetchMessagesSilent,
  } = useMessages(activeConversationId);

  const refreshMessages = useCallback(async () => {
    if (refetchMessagesSilent) {
      await refetchMessagesSilent();
    }
  }, [refetchMessagesSilent]);

  const {
    sendMessage: send,
    isStreaming,
    cancelStream,
  } = useSendMessage({
    conversationId: activeConversationId || '',
    onStreamStart: () => {
      setStreamingContent('');
      if (activeConversation?.status === 'employee') return;
      // Add placeholder message for streaming with unique ID
      addMessage({
        id: crypto.randomUUID(),
        conversation_id: activeConversationId || '',
        enterprise_id: activeConversation?.enterprise_id || '',
        role: 'assistant',
        content: '',
        response_type: null,
        total_tokens: null,
        created_at: new Date().toISOString(),
      });
    },
    onStreamChunk: (content) => {
      setStreamingContent(content);
      updateLastMessage(content);
    },
    onComplete: (message) => {
      setStreamingContent('');
      if (!message.content) {
        // Only remove placeholder if one was added (not employee status)
        if (activeConversation?.status !== 'employee') {
          removeLastMessage();
        }
        return;
      }
      updateLastMessage({
        content: message.content,
        response_type: message.response_type,
        answer_type: message.answer_type ?? undefined,
      });
      // A rights-command directive is an answer, not a failure to answer, so
      // it must never open the "talk to a person?" modal. Checked explicitly
      // rather than relying on the response_type the backend happens to send.
      const isRightsDirective =
        message.answer_type === 'data_export_offer' ||
        message.answer_type === 'data_erasure_offer';
      const isHandoffProposal =
        !isRightsDirective &&
        (message.response_type === 'not_answered' ||
          message.answer_type === 'handoff_proposal');
      if (isHandoffProposal && message.conversation_id) {
        setHandoffProposals((prev) => ({
          ...prev,
          [message.conversation_id]: true,
        }));
      }
      // Refresh conversation to get updated title (set by backend after first response)
      if (message.conversation_id) {
        refreshConversation(message.conversation_id);
      }
    },
    onError: (error) => {
      setStreamingContent('');
      updateLastMessage(error.message || 'No information was found.');
    },
  });

  const createConversation = useCallback(
    async (enterprise_id: string) => {
      const conv = await createConv(enterprise_id);
      if (!conv) {
        throw new Error('User not authenticated');
      }
      setActiveConversationId(conv.id);
      return conv;
    },
    [createConv]
  );

  const deleteConversation = useCallback(
    async (id: string) => {
      await deleteConv(id);
      if (activeConversationId === id) {
        setActiveConversationId(null);
      }
    },
    [deleteConv, activeConversationId]
  );

  const requestHuman = useCallback(
    async (conversationId: string) => {
      await conversationsApi.open(conversationId);
      await refreshConversation(conversationId);
    },
    [refreshConversation]
  );

  const acceptHandoff = useCallback(async () => {
    if (!activeConversationId) return;
    try {
      await requestHuman(activeConversationId);
    } finally {
      setHandoffProposals((prev) => {
        const next = { ...prev };
        delete next[activeConversationId];
        return next;
      });
    }
  }, [activeConversationId, requestHuman]);

  const rejectHandoff = useCallback(() => {
    if (!activeConversationId) return;
    setHandoffProposals((prev) => {
      const next = { ...prev };
      delete next[activeConversationId];
      return next;
    });
  }, [activeConversationId]);

  const refreshActiveConversation = useCallback(async () => {
    if (activeConversationId) {
      await refreshConversation(activeConversationId);
    }
  }, [activeConversationId, refreshConversation]);

  useEffect(() => {
    if (activeConversationId) {
      refreshConversation(activeConversationId).catch(() => {});
    }
  }, [activeConversationId, refreshConversation]);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConversationId) ?? null,
    [conversations, activeConversationId]
  );

  useEffect(() => {
    if (typeof document === 'undefined') return;
    const org = activeConversation
      ? orgCache.get(activeConversation.enterprise_id)
      : null;
    document.title = org ? `EuroBot | ${org.title}` : 'EuroBot';
  }, [activeConversation, orgCache]);

  const sendMessage = useCallback(
    async (content: string) => {
      if (!activeConversationId) return;

      // Add user message immediately
      const userMessage: ChatMessage = {
        id: crypto.randomUUID(),
        conversation_id: activeConversationId,
        enterprise_id: activeConversation?.enterprise_id || '',
        role: 'user',
        content,
        response_type: null,
        total_tokens: null,
        created_at: new Date().toISOString(),
      };
      addMessage(userMessage);

      // Send and stream response
      await send(content, activeConversationId);
    },
    [activeConversationId, activeConversation, addMessage, send]
  );

  return (
    <ChatContext.Provider
      value={{
        conversations,
        conversationsLoading,
        conversationsError,
        activeConversationId,
        activeConversation,
        setActiveConversationId,
        createConversation,
        deleteConversation,
        orgCache,
        refreshOrgCache,
        messages,
        messagesLoading,
        messagesError,
        refreshMessages,
        isStreaming,
        streamingContent,
        sendMessage,
        cancelStream,
        showHandoffModal:
          activeConversationId != null &&
          activeConversationId in handoffProposals,
        acceptHandoff,
        rejectHandoff,
        requestHuman,
        refreshActiveConversation,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChatContext() {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error('useChatContext must be used within ChatProvider');
  }
  return context;
}
