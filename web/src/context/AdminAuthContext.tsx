'use client';

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { useRouter } from 'next/navigation';
import { ADMIN_TOKEN_KEY, adminApi } from '@/api';
import type { AdminIdentity, AdminLoginRequest } from '@/types';

interface AdminJWTPayload {
  sub: string;
  is_platform_admin: boolean;
  exp: number;
  iat: number;
}

function decodeAdminToken(token: string): AdminIdentity | null {
  try {
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    const payload: AdminJWTPayload = JSON.parse(jsonPayload);
    if (!payload.is_platform_admin) return null;
    return { email: payload.sub, exp: payload.exp };
  } catch {
    return null;
  }
}

function isAdminTokenExpired(identity: AdminIdentity): boolean {
  return Date.now() >= identity.exp * 1000 - 60_000;
}

interface AdminAuthContextValue {
  admin: AdminIdentity | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (data: AdminLoginRequest) => Promise<void>;
  logout: () => void;
}

const AdminAuthContext = createContext<AdminAuthContextValue | null>(null);

export function AdminAuthProvider({ children }: { children: ReactNode }) {
  const [admin, setAdmin] = useState<AdminIdentity | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    const stored = localStorage.getItem(ADMIN_TOKEN_KEY);
    if (stored) {
      const identity = decodeAdminToken(stored);
      if (identity && !isAdminTokenExpired(identity)) {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setToken(stored);
        setAdmin(identity);
      } else {
        localStorage.removeItem(ADMIN_TOKEN_KEY);
      }
    }
    setIsLoading(false);
  }, []);

  const login = useCallback(
    async (data: AdminLoginRequest) => {
      const response = await adminApi.login(data);
      const identity = decodeAdminToken(response.access_token);
      if (!identity) {
        throw new Error('Invalid admin token received');
      }
      localStorage.setItem(ADMIN_TOKEN_KEY, response.access_token);
      setToken(response.access_token);
      setAdmin(identity);
      router.push('/admin');
    },
    [router]
  );

  const logout = useCallback(() => {
    localStorage.removeItem(ADMIN_TOKEN_KEY);
    setToken(null);
    setAdmin(null);
    router.push('/admin/login');
  }, [router]);

  return (
    <AdminAuthContext.Provider
      value={{
        admin,
        token,
        isLoading,
        isAuthenticated: !!admin && !!token,
        login,
        logout,
      }}
    >
      {children}
    </AdminAuthContext.Provider>
  );
}

export function useAdminAuth() {
  const context = useContext(AdminAuthContext);
  if (!context) {
    throw new Error('useAdminAuth must be used within AdminAuthProvider');
  }
  return context;
}
