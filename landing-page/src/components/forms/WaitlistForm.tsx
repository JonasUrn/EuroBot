'use client';

import { useState, type FormEvent } from 'react';
import { Button, Input, Checkbox } from '@/components/ui';
import type { ApiResponse } from '@/types';

export function WaitlistForm() {
  const [email, setEmail] = useState('');
  const [consent, setConsent] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<'idle' | 'success' | 'error'>('idle');
  const [message, setMessage] = useState('');

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setStatus('idle');
    setMessage('');

    if (!email.trim()) {
      setStatus('error');
      setMessage('Enter your email address to join.');
      return;
    }

    if (!consent) {
      setStatus('error');
      setMessage(
        'Tick the box to join. We only use your email for early-access updates.'
      );
      return;
    }

    setIsLoading(true);

    try {
      const res = await fetch('/api/waitlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim(), marketingConsent: true }),
      });

      const data: ApiResponse = await res.json();

      if (res.ok) {
        setStatus('success');
        setMessage(data.message);
        setEmail('');
        setConsent(false);
      } else {
        setStatus('error');
        setMessage(data.message);
      }
    } catch {
      setStatus('error');
      setMessage(
        'Could not reach the server. Check your connection and try again.'
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-md">
      <div className="flex flex-col gap-3 sm:flex-row">
        <Input
          type="email"
          placeholder="you@company.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="flex-1 py-3 text-[14px]"
          aria-label="Email address"
        />
        <Button
          type="submit"
          size="lg"
          isLoading={isLoading}
          className="shrink-0"
        >
          Join Waitlist
        </Button>
      </div>
      <div className="mt-3">
        <Checkbox
          id="marketing-consent"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          label="Email me about EuroBot early access and product updates."
        />
      </div>
      {message && (
        <p
          role="status"
          className={`mt-3 text-[12.5px] ${status === 'success' ? 'text-[var(--sage-deep)]' : 'text-[var(--clay-deep)]'}`}
        >
          {message}
        </p>
      )}
    </form>
  );
}
