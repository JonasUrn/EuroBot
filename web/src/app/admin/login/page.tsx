'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Badge, Button, Input, labelClass } from '@/components/ui';
import { useAdminAuth } from '@/context/AdminAuthContext';

export default function AdminLoginPage() {
  const { login, isAuthenticated, isLoading } = useAdminAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace('/admin');
    }
  }, [isLoading, isAuthenticated, router]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    if (!email || !password) {
      setError('Email and password are required.');
      return;
    }
    setSubmitting(true);
    try {
      await login({ email: email.trim(), password });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'That sign-in did not work.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="grid min-h-[100dvh] place-items-center bg-[var(--bg)] px-5 py-16 text-[var(--fg)]">
      <div className="w-full max-w-[392px]">
        <div className="flex items-center gap-2.5">
          <div className="grid h-[30px] w-[30px] place-items-center rounded-[10px] bg-[var(--fg)] text-[12.5px] font-bold text-[var(--fg-inverse)]">
            E
          </div>
          <span className="text-[15px] font-semibold tracking-[-0.01em]">
            EuroBot control
          </span>
          <Badge variant="dark" mono>
            Internal
          </Badge>
        </div>

        <h1 className="mt-7 text-[26px] font-semibold tracking-[-0.02em]">
          Sign in
        </h1>
        <p className="mt-2 text-[14px] text-[var(--fg-muted)]">
          Platform operators only.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-3.5">
          <div>
            <label htmlFor="admin-email" className={labelClass}>
              Email
            </label>
            <Input
              id="admin-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
              disabled={submitting}
            />
          </div>

          <div>
            <label htmlFor="admin-password" className={labelClass}>
              Password
            </label>
            <Input
              id="admin-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              disabled={submitting}
            />
          </div>

          {error && (
            <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
              {error}
            </p>
          )}

          <Button
            type="submit"
            size="lg"
            disabled={submitting}
            isLoading={submitting}
            className="mt-1 w-full"
          >
            Sign in
          </Button>
        </form>
      </div>
    </main>
  );
}
