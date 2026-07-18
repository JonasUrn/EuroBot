import type { User, UserRole } from '@/types';

interface JWTPayload {
  sub: string;
  email: string;
  role: UserRole;
  enterprise_id: string | null;
  exp: number;
  iat: number;
}

export function decodeJWT(token: string): User {
  try {
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    const payload: JWTPayload = JSON.parse(jsonPayload);
    return {
      id: payload.sub,
      email: payload.email,
      role: payload.role,
      enterprise_id: payload.enterprise_id,
    };
  } catch {
    throw new Error('Invalid token format');
  }
}

export function isTokenExpired(token: string): boolean {
  try {
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = atob(base64);
    const payload: JWTPayload = JSON.parse(jsonPayload);
    // Add 60 second buffer for clock skew
    return Date.now() >= payload.exp * 1000 - 60000;
  } catch {
    return true;
  }
}
