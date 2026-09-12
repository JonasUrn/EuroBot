'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context';
import { Input } from '@/components/ui';
import { Button } from '@/components/ui';
import type { CustomerRegisterRequest } from '@/types';
import { AuthShell } from './AuthShell';

interface CustomerRegisterFormProps {
  orgId?: string;
}

export function CustomerRegisterForm({ orgId }: CustomerRegisterFormProps) {
  const { registerCustomer, isLoading } = useAuth();
  const [formData, setFormData] = useState<CustomerRegisterRequest>({
    email: '',
    password: '',
    privacy_accepted: false,
  });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (orgId && /^[a-f0-9]{24}$/.test(orgId)) {
      sessionStorage.setItem('pending_org_id', orgId);
    }
  }, [orgId]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value, type, checked } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);

    if (!formData.email || !formData.password) {
      setError('Email and password are required');
      return;
    }

    if (!formData.email.includes('@')) {
      setError('Please enter a valid email');
      return;
    }

    if (!formData.privacy_accepted) {
      setError('You must accept the privacy policy and demo disclaimer');
      return;
    }

    try {
      await registerCustomer(formData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Registration failed. Please try again.'
      );
    }
  };

  return (
    <AuthShell
      eyebrow="Customer registration"
      title="Create your account"
      subtitle="One account for all your company support"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
            {error}
          </div>
        )}

        <div>
          <label
            htmlFor="email"
            className="mb-1.5 block text-[12.5px] font-semibold"
          >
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

        <label className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-sunken)] p-3.5 text-[12.5px] leading-[1.55] text-[var(--fg-muted)]">
          <input
            type="checkbox"
            name="privacy_accepted"
            checked={formData.privacy_accepted}
            onChange={handleChange}
            className="mt-0.5 h-[15px] w-[15px] accent-[var(--indigo)]"
          />
          <span>
            I agree to the demo disclaimer and{' '}
            <Link href="/privacy" className="font-semibold">
              privacy policy
            </Link>
            .
          </span>
        </label>

        <div>
          <label
            htmlFor="password"
            className="mb-1.5 block text-[12.5px] font-semibold"
          >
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
        </div>

        <Button type="submit" disabled={isLoading} className="w-full">
          {isLoading ? 'Creating account...' : 'Create Account'}
        </Button>
      </form>

      <div className="mt-6 space-y-2 text-[12.5px] text-[var(--fg-subtle)]">
        <p>
          Already have an account?{' '}
          <Link
            href={orgId ? `/?org_id=${orgId}` : '/'}
            className="font-semibold"
          >
            Sign in
          </Link>
        </p>
        {!orgId && (
          <p>
            Registering a company instead?{' '}
            <Link href="/register" className="font-semibold">
              Company registration
            </Link>
          </p>
        )}
      </div>
    </AuthShell>
  );
}
