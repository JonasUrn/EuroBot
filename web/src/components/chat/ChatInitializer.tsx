'use client';

import { useEffect } from 'react';
import { useChatContext } from '@/context';

interface ChatInitializerProps {
  initialConversationId: string | null;
}

export function ChatInitializer({
  initialConversationId,
}: ChatInitializerProps) {
  const { setActiveConversationId } = useChatContext();

  useEffect(() => {
    if (initialConversationId) {
      setActiveConversationId(initialConversationId);
    }
  }, [initialConversationId, setActiveConversationId]);

  return null;
}
