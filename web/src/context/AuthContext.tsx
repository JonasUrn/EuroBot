'use client';

import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from 'react';
import { useRouter } from 'next/navigation';
import { authApi, conversationsApi } from '@/api';
import { decodeJWT, isTokenExpired } from '@/lib';
import type {
  User,
  LoginRequest,
  RegisterRequest,
  CustomerRegisterRequest,
} from '@/types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  registerCustomer: (data: CustomerRegisterRequest) => Promise<void>;
  logout: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

function getRedirectPath(decoded: User): string {
  if (decoded.role === 'user') return '/chat';
  if (!decoded.enterprise_id) return '/';
  return `/${decoded.enterprise_id}/admin`;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    const storedToken = localStorage.getItem('access_token');
    if (storedToken && !isTokenExpired(storedToken)) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setToken(storedToken);
      setUser(decodeJWT(storedToken));
    }
    setIsLoading(false);
  }, []);

  const handlePostAuth = useCallback(
    async (access_token: string) => {
      localStorage.setItem('access_token', access_token);
      const decoded = decodeJWT(access_token);

      const pendingOrgId = sessionStorage.getItem('pending_org_id');
      if (decoded.role === 'user' && pendingOrgId) {
        sessionStorage.removeItem('pending_org_id');
        try {
          // Create conversation BEFORE setting user state so that
          // fetchConversations (triggered by user change) fires after
          // the conversation already exists in the DB.
          const conversation = await conversationsApi.create(pendingOrgId);
          setToken(access_token);
          setUser(decoded);
          router.push(`/chat?conversation_id=${conversation.id}`);
        } catch {
          setToken(access_token);
          setUser(decoded);
          router.push('/chat');
        }
      } else {
        setToken(access_token);
        setUser(decoded);
        router.push(getRedirectPath(decoded));
      }
    },
    [router]
  );

  const login = useCallback(
    async (data: LoginRequest) => {
      const response = await authApi.login(data);
      await handlePostAuth(response.access_token);
    },
    [handlePostAuth]
  );

  const register = useCallback(
    async (data: RegisterRequest) => {
      const response = await authApi.register(data);
      await handlePostAuth(response.access_token);
    },
    [handlePostAuth]
  );

  const registerCustomer = useCallback(
    async (data: CustomerRegisterRequest) => {
      const response = await authApi.registerCustomer(data);
      await handlePostAuth(response.access_token);
    },
    [handlePostAuth]
  );

  const logout = useCallback(() => {
    localStorage.removeItem('access_token');
    setToken(null);
    setUser(null);
    router.push('/');
  }, [router]);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: !!user && !!token,
        login,
        register,
        registerCustomer,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
}
