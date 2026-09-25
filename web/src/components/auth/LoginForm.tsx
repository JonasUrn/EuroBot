'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useAuth } from '@/context';
import { Button, Input, labelClass } from '@/components/ui';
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
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to answer your customers."
    >
      <form onSubmit={handleSubmit} className="flex flex-col gap-3.5">
        {error && (
          <div className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
            {error}
          </div>
        )}

        <div>
          <label htmlFor="email" className={labelClass}>
            Work email
          </label>
          <Input
            id="email"
            name="email"
            type="email"
            placeholder="you@company.com"
            value={formData.email}
            onChange={handleChange}
            disabled={isLoading}
          />
        </div>

        <div>
          <div className="mb-1.5 flex items-baseline justify-between">
            <label htmlFor="password" className="text-[12.5px] font-semibold">
              Password
            </label>
            <Link href="/forgot-password" className="text-[12px] font-semibold">
              Forgot it?
            </Link>
          </div>
          <Input
            id="password"
            name="password"
            type="password"
            placeholder="••••••••••"
            value={formData.password}
            onChange={handleChange}
            disabled={isLoading}
          />
        </div>

        <Button
          type="submit"
          size="lg"
          isLoading={isLoading}
          disabled={isLoading}
          className="mt-1 w-full"
        >
          Sign in
        </Button>
      </form>

      <div className="my-6 flex items-center gap-3">
        <span className="h-px flex-1 bg-[var(--border)]" />
        <span className="font-mono text-[10px] tracking-[0.1em] text-[var(--fg-faint)] uppercase">
          or
        </span>
        <span className="h-px flex-1 bg-[var(--border)]" />
      </div>

      <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-raised)] px-4.5 py-4">
        <p className="text-[13.5px] font-semibold">
          Just here to ask something?
        </p>
        <p className="mt-1.5 mb-3 text-[12.5px] leading-[1.55] text-[var(--fg-muted)]">
          Customers get their own account — no company details needed.
        </p>
        <Link href={`/register/customer${orgId ? `?org_id=${orgId}` : ''}`}>
          <Button variant="secondary" size="sm">
            Create a customer account
          </Button>
        </Link>
      </div>

      {!orgId && (
        <p className="mt-5.5 text-[12.5px] text-[var(--fg-subtle)]">
          Running a company?{' '}
          <Link href="/register" className="font-semibold">
            Create a workspace
          </Link>
        </p>
      )}
    </AuthShell>
  );
}
