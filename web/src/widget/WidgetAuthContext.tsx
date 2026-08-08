import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { AuthContext } from '@/context/AuthContext';
import { authApi } from '@/api';
import { decodeJWT, isTokenExpired } from '@/lib';
import type { User } from '@/types';

const WIDGET_TOKEN_KEY = 'flowabot_widget_token';
const resumeKey = (enterpriseId: string) =>
  `flowabot_widget_resume_${enterpriseId}`;

interface WidgetHistoryContextValue {
  isRemembered: boolean;
  rememberChats: () => Promise<void>;
  forgetChats: () => Promise<void>;
}

const WidgetHistoryContext = createContext<WidgetHistoryContextValue | null>(
  null
);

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
  const [isRemembered, setIsRemembered] = useState(false);

  const applyAccessToken = useCallback((accessToken: string) => {
    localStorage.setItem(WIDGET_TOKEN_KEY, accessToken);
    setToken(accessToken);
    setUser(decodeJWT(accessToken));
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function init() {
      const stored = localStorage.getItem(WIDGET_TOKEN_KEY);
      if (stored && !isTokenExpired(stored)) {
        try {
          const decoded = decodeJWT(stored);
          if (
            decoded.role === 'anonymous' &&
            decoded.enterprise_id === enterpriseId
          ) {
            if (!cancelled) {
              setToken(stored);
              setUser(decoded);
              setIsRemembered(
                Boolean(localStorage.getItem(resumeKey(enterpriseId)))
              );
              setIsLoading(false);
            }
            return;
          }
        } catch {
          // Fall through to the scoped resume credential.
        }
      }
      localStorage.removeItem(WIDGET_TOKEN_KEY);

      const browserToken = localStorage.getItem(resumeKey(enterpriseId));
      if (browserToken) {
        try {
          const response = await authApi.resumeBrowserSession(
            enterpriseId,
            browserToken
          );
          if (!cancelled) {
            localStorage.setItem(
              resumeKey(enterpriseId),
              response.browser_token
            );
            applyAccessToken(response.access_token);
            setIsRemembered(true);
            setIsLoading(false);
          }
          return;
        } catch {
          localStorage.removeItem(resumeKey(enterpriseId));
        }
      }

      try {
        const response = await authApi.createAnonymous(enterpriseId);
        if (!cancelled) applyAccessToken(response.access_token);
      } catch {
        // Remains unauthenticated.
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    void init();
    return () => {
      cancelled = true;
    };
  }, [applyAccessToken, enterpriseId]);

  const rememberChats = useCallback(async () => {
    const response = await authApi.createBrowserSession();
    localStorage.setItem(resumeKey(enterpriseId), response.browser_token);
    setIsRemembered(true);
  }, [enterpriseId]);

  const forgetChats = useCallback(async () => {
    const browserToken = localStorage.getItem(resumeKey(enterpriseId));
    try {
      if (browserToken) await authApi.revokeBrowserSession(browserToken);
    } finally {
      localStorage.removeItem(resumeKey(enterpriseId));
      setIsRemembered(false);
    }
  }, [enterpriseId]);

  const logout = useCallback(() => {
    localStorage.removeItem(WIDGET_TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const historyValue = useMemo(
    () => ({ isRemembered, rememberChats, forgetChats }),
    [forgetChats, isRemembered, rememberChats]
  );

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
      <WidgetHistoryContext.Provider value={historyValue}>
        {children}
      </WidgetHistoryContext.Provider>
    </AuthContext.Provider>
  );
}

export function useWidgetHistory() {
  const context = useContext(WidgetHistoryContext);
  if (!context) {
    throw new Error('useWidgetHistory must be used within WidgetAuthProvider');
  }
  return context;
}
