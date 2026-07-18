'use client';

import { useState, useCallback } from 'react';

interface ToastState {
  message: string;
  type: 'error' | 'info';
}

export function useToast() {
  const [toast, setToast] = useState<ToastState | null>(null);

  const showToast = useCallback(
    (message: string, type: 'error' | 'info' = 'error') => {
      setToast({ message, type });
    },
    []
  );

  const dismissToast = useCallback(() => {
    setToast(null);
  }, []);

  return { toast, showToast, dismissToast };
}
