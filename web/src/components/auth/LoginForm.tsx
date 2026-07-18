'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useAuth } from '@/context';
import { Input } from '@/components/ui';
import { Button } from '@/components/ui';
import type { LoginRequest } from '@/types';
import { AuthShell } from './AuthShell';

export function LoginForm() {
  const { login, isLoading } = useAuth();
  const searchParams = useSearchParams();
  const orgId = searchParams.get('org_id');

  useEffect(() => {
    if (orgId && /^[a-f0-9]{24}$/.test(orgId)) {
      sessionStorage.setItem('pending_org_id', orgId);
    }
  }, [orgId]);
  const [formData, setFormData] = useState<LoginRequest>({
    email: '',
    password: '',
  });
  const [error, setError] = useState<string | null>(null);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: value,
    }));
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);

    // Validation
    if (!formData.email || !formData.password) {
      setError('Email and password are required');
      return;
    }

    if (!formData.email.includes('@')) {
      setError('Please enter a valid email');
      return;
    }

    try {
      await login(formData);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Login failed. Please try again.'
      );
    }
  };

  return (
    <AuthShell title="Sign in" subtitle="Access your Flowabot workspace">
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <div>
          <label htmlFor="email" className="block text-sm font-medium mb-2">
            Email
          </label>
          <Input
            id="email"
            name="email"
            type="email"
            placeholder="you@example.com"
            value={formData.email}
            onChange={handleChange}
            disabled={isLoading}
            className="w-full"
          />
        </div>

        <div>
          <label htmlFor="password" className="block text-sm font-medium mb-2">
            Password
          </label>
          <Input
            id="password"
            name="password"
            type="password"
            placeholder="••••••••"
            value={formData.password}
            onChange={handleChange}
            disabled={isLoading}
            className="w-full"
          />
          <div className="mt-2 text-right">
            <Link
              href="/forgot-password"
              className="text-sm text-[#5864f2] hover:underline font-medium"
            >
              Forgot password?
            </Link>
          </div>
        </div>

        <Button type="submit" disabled={isLoading} className="w-full">
          {isLoading ? 'Signing in...' : 'Sign In'}
        </Button>
      </form>

      <div className="mt-6 space-y-2 text-center text-sm text-[#64748b]">
        {!orgId && (
          <p>
            Registering a company?{' '}
            <Link
              href="/register"
              className="text-[#5864f2] hover:underline font-medium"
            >
              Company registration
            </Link>
          </p>
        )}
        <p>
          Are you a customer?{' '}
          <Link
            href={`/register/customer${orgId ? `?org_id=${orgId}` : ''}`}
            className="text-[#5864f2] hover:underline font-medium"
          >
            Customer registration
          </Link>
        </p>
      </div>
    </AuthShell>
  );
}
