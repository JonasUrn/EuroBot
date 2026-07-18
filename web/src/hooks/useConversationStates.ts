'use client';

import { useCallback, useEffect, useState } from 'react';
import { conversationsApi } from '@/api';
import type { ConversationStatus } from '@/types';

const ALLOWED_STATES: ConversationStatus[] = [
  'bot',
  'open',
  'employee',
  'closed',
];

export function useConversationStates() {
  const [states, setStates] = useState<ConversationStatus[]>(ALLOWED_STATES);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const fetchStates = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await conversationsApi.listStates();
      const normalized = ALLOWED_STATES.filter((state) =>
        response.includes(state)
      );
      setStates(normalized.length > 0 ? normalized : ALLOWED_STATES);
      setError(null);
    } catch (err) {
      setStates(ALLOWED_STATES);
      setError(
        err instanceof Error
          ? err
          : new Error('Failed to fetch conversation states')
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStates();
  }, [fetchStates]);

  return { states, isLoading, error, refetch: fetchStates };
}
