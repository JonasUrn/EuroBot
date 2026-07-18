'use client';

import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { authApi } from '@/api';
import { AuthShell } from '@/components/auth';
import { Button, Input } from '@/components/ui';

function AcceptInviteContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const [password, setPassword] = useState('');
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    if (!token) {
      setError('Missing invite token');
      return;
    }
    if (!privacyAccepted) {
      setError('You must accept the privacy policy and demo disclaimer');
      return;
    }
    setIsSubmitting(true);
    try {
      await authApi.acceptInvite({
        token,
        password,
        privacy_accepted: privacyAccepted,
      });
      router.push('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invite activation failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle="Invitation links are valid for 7 days."
    >
      <form onSubmit={onSubmit} className="space-y-4">
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}
        <div>
          <label htmlFor="password" className="block text-sm font-medium mb-2">
            New password
          </label>
          <Input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
            minLength={8}
            required
          />
        </div>
        <label className="flex items-start gap-3 rounded-lg border border-[#dbe3f4] bg-[#f8fafc] p-3 text-sm text-[#475569]">
          <input
            type="checkbox"
            checked={privacyAccepted}
            onChange={(e) => setPrivacyAccepted(e.target.checked)}
            className="mt-1 h-4 w-4"
          />
          <span>
            I agree to the demo disclaimer and{' '}
            <Link href="/privacy" className="text-[#5864f2] font-medium">
              privacy policy
            </Link>
            .
          </span>
        </label>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Activating...' : 'Activate Account'}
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

export default function AcceptInvitePage() {
  return (
    <Suspense>
      <AcceptInviteContent />
    </Suspense>
  );
}
