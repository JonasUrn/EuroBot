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
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}
        {submitted && (
          <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded text-emerald-700 text-sm">
            Reset link has been sent.
          </div>
        )}
        <div>
          <label htmlFor="email" className="block text-sm font-medium mb-2">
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

      <p className="mt-6 text-center text-sm text-[#64748b]">
        <Link href="/" className="text-[#5864f2] hover:underline font-medium">
          Back to sign in
        </Link>
      </p>
    </AuthShell>
  );
}
