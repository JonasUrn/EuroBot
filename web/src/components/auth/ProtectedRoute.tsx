'use client';

import { useEffect, ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context';
import { Spinner } from '@/components/ui';
import type { UserRole } from '@/types';

interface ProtectedRouteProps {
  children: ReactNode;
  requiredOrgId?: string;
  allowedRoles?: UserRole[];
}

export function ProtectedRoute({
  children,
  requiredOrgId,
  allowedRoles,
}: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/');
    }
  }, [isAuthenticated, isLoading, router]);

  // Validate organization ID if provided (admin panel only)
  useEffect(() => {
    if (
      !isLoading &&
      isAuthenticated &&
      requiredOrgId &&
      user?.enterprise_id !== requiredOrgId
    ) {
      router.push(`/${user?.enterprise_id}/admin`);
    }
  }, [isAuthenticated, isLoading, requiredOrgId, user, router]);

  // Enforce role-based access
  useEffect(() => {
    if (!isLoading && isAuthenticated && allowedRoles && user) {
      if (!allowedRoles.includes(user.role)) {
        const destination =
          user.role === 'user' ? '/chat' : `/${user.enterprise_id}/admin`;
        router.push(destination);
      }
    }
  }, [isAuthenticated, isLoading, allowedRoles, user, router]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[100dvh] bg-[var(--bg)]">
        <Spinner />
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  // Prevent flash of wrong content while role or org redirect is in-flight
  if (allowedRoles && user && !allowedRoles.includes(user.role)) {
    return null;
  }

  if (requiredOrgId && user?.enterprise_id !== requiredOrgId) {
    return null;
  }

  return <>{children}</>;
}
