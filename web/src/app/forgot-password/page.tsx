'use client';

import { useState } from 'react';
import Link from 'next/link';
import { authApi } from '@/api';
import { AuthShell } from '@/components/auth';
import { Button, Input } from '@/components/ui';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await authApi.forgotPassword({ email: email.trim() });
      setSubmitted(true);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Request failed';
      try {
        const parsed = JSON.parse(message);
        setError(parsed.detail ?? message);
      } catch {
        setError(message);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Reset password"
      subtitle="Enter your email to get a password reset link"
    >
      <form onSubmit={onSubmit} className="space-y-4">
        {error && (
          <div className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
            {error}
          </div>
        )}
        {submitted && (
          <div className="rounded-xl bg-[var(--sage)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[#41573D]">
            Reset link has been sent.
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
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            required
          />
        </div>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Sending...' : 'Send Reset Link'}
        </Button>
      </form>

      <p className="mt-6 text-[12.5px] text-[var(--fg-subtle)]">
        <Link href="/" className="font-semibold">
          Back to sign in
        </Link>
      </p>
    </AuthShell>
  );
}
