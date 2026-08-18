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
import { authApi, consentApi } from '@/api';
import { decodeJWT, isTokenExpired } from '@/lib';
import type { User } from '@/types';
import {
  WIDGET_TOKEN_KEY,
  isRemembered as readIsRemembered,
  moveStored,
  readStored,
  removeStored,
  resumeKey,
  writeStored,
} from './widgetTokenStorage';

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

  const applyAccessToken = useCallback(
    (accessToken: string, persist: boolean) => {
      writeStored(WIDGET_TOKEN_KEY, accessToken, persist);
      setToken(accessToken);
      setUser(decodeJWT(accessToken));
    },
    []
  );

  useEffect(() => {
    let cancelled = false;

    async function init() {
      // Where the resume credential sits is the source of truth for whether
      // this browser was opted in, so it is read before anything else.
      const remembered = readIsRemembered(enterpriseId);

      const stored = readStored(WIDGET_TOKEN_KEY);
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
              setIsRemembered(remembered);
              setIsLoading(false);
            }
            return;
          }
        } catch {
          // Fall through to the scoped resume credential.
        }
      }
      removeStored(WIDGET_TOKEN_KEY);

      const browserToken = readStored(resumeKey(enterpriseId));
      if (browserToken) {
        try {
          const response = await authApi.resumeBrowserSession(
            enterpriseId,
            browserToken
          );
          if (!cancelled) {
            // A resume credential only exists because the user opted in, so
            // the rotated one and the access token both persist.
            writeStored(resumeKey(enterpriseId), response.browser_token, true);
            applyAccessToken(response.access_token, true);
            setIsRemembered(true);
            setIsLoading(false);
          }
          return;
        } catch {
          removeStored(resumeKey(enterpriseId));
        }
      }

      try {
        const response = await authApi.createAnonymous(enterpriseId);
        // Session-scoped until the user asks to be remembered.
        if (!cancelled) applyAccessToken(response.access_token, false);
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
    writeStored(resumeKey(enterpriseId), response.browser_token, true);
    // Promote the identity too, otherwise the resume credential outlives the
    // token it belongs to and the next visit starts a second anonymous user.
    moveStored(WIDGET_TOKEN_KEY, true);
    setIsRemembered(true);
    // Persisting history across sessions is the part that actually runs on
    // consent, so this is where the server-side record is created.
    await consentApi.give('chat_history_persistence');
  }, [enterpriseId]);

  const forgetChats = useCallback(async () => {
    const browserToken = readStored(resumeKey(enterpriseId));
    try {
      if (browserToken) await authApi.revokeBrowserSession(browserToken);
      // Withdrawal has to reach the server: it revokes every resume credential
      // for this user, so clearing browser storage alone would leave a working
      // credential behind.
      await consentApi.withdraw('chat_history_persistence');
    } finally {
      removeStored(resumeKey(enterpriseId));
      // Demote rather than drop: the user is still mid-conversation, they just
      // do not want it to survive this session.
      moveStored(WIDGET_TOKEN_KEY, false);
      setIsRemembered(false);
    }
  }, [enterpriseId]);

  const logout = useCallback(() => {
    removeStored(WIDGET_TOKEN_KEY);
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
