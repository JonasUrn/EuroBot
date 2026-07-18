import { useState, useEffect, useCallback, type ReactNode } from 'react';
import { AuthContext } from '@/context/AuthContext';
import { authApi } from '@/api';
import { decodeJWT, isTokenExpired } from '@/lib';
import type { User } from '@/types';

const WIDGET_TOKEN_KEY = 'flowabot_widget_token';

interface WidgetAuthProviderProps {
  children: ReactNode;
  enterpriseId: string;
}

export function WidgetAuthProvider({
  children,
  enterpriseId,
}: WidgetAuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function init() {
      const stored = localStorage.getItem(WIDGET_TOKEN_KEY);
      if (stored && !isTokenExpired(stored)) {
        try {
          const decoded = decodeJWT(stored);
          if (
            decoded.role === 'anonymous' &&
            decoded.enterprise_id === enterpriseId
          ) {
            setToken(stored);
            setUser(decoded);
            setIsLoading(false);
            return;
          }
        } catch {
          // fall through — token malformed
        }
      }

      try {
        const response = await authApi.createAnonymous(enterpriseId);
        localStorage.setItem(WIDGET_TOKEN_KEY, response.access_token);
        setToken(response.access_token);
        setUser(decodeJWT(response.access_token));
      } catch {
        // remains unauthenticated
      } finally {
        setIsLoading(false);
      }
    }
    void init();
  }, [enterpriseId]);

  const logout = useCallback(() => {
    localStorage.removeItem(WIDGET_TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: !!user && !!token,
        login: async () => {},
        register: async () => {},
        registerCustomer: async () => {},
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
