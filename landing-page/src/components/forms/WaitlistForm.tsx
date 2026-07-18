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
      setMessage('Please enter your email address.');
      return;
    }

    if (!consent) {
      setStatus('error');
      setMessage('Please agree to receive marketing emails.');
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
      setMessage('Something went wrong. Please try again.');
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
          className="flex-1"
          aria-label="Email address"
        />
        <Button
          type="submit"
          size="md"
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
          label="I agree to receive marketing emails and updates about Flowabot."
        />
      </div>
      {message && (
        <p
          className={`mt-3 text-sm ${status === 'success' ? 'text-green-400' : 'text-red-400'}`}
        >
          {message}
        </p>
      )}
    </form>
  );
}
