'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context';
import { Button, Input } from '@/components/ui';
import { securityApi } from '@/api';
import { encryptWithPublicKey } from '@/lib';
import type { PlanType } from '@/types';
import { AuthShell } from './AuthShell';
import { PlanSelector } from './PlanSelector';

function getErrorMessage(err: unknown, fallback: string) {
  if (!(err instanceof Error)) return fallback;
  try {
    const parsed = JSON.parse(err.message);
    return parsed.detail ?? fallback;
  } catch {
    return err.message || fallback;
  }
}

export function RegisterForm() {
  const { register, isLoading } = useAuth();
  const [formData, setFormData] = useState({
    signup_code: '',
    company_name: '',
    admin_email: '',
    admin_password: '',
    confirm_password: '',
    openai_api_key: '',
    privacy_accepted: false,
  });
  const [planType, setPlanType] = useState<PlanType>('trial');
  const [error, setError] = useState<string | null>(null);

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

    if (
      !formData.signup_code.trim() ||
      !formData.company_name ||
      !formData.admin_email ||
      !formData.admin_password ||
      !formData.confirm_password
    ) {
      setError('All fields are required, including the signup code.');
      return;
    }

    if (!formData.admin_email.includes('@')) {
      setError('Enter a valid admin email.');
      return;
    }

    if (formData.admin_password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }

    if (formData.admin_password !== formData.confirm_password) {
      setError('Passwords do not match.');
      return;
    }

    if (!formData.privacy_accepted) {
      setError('You must accept the privacy policy and demo disclaimer.');
      return;
    }

    if (planType === 'byok' && !formData.openai_api_key.trim()) {
      setError('OpenAI API key is required for the BYOK plan.');
      return;
    }

    try {
      let encryptedKey: string | null = null;
      if (planType === 'byok') {
        const { public_key } = await securityApi.getPublicKey();
        encryptedKey = await encryptWithPublicKey(
          formData.openai_api_key.trim(),
          public_key
        );
      }

      await register({
        company_name: formData.company_name.trim(),
        admin_email: formData.admin_email.trim(),
        admin_password: formData.admin_password,
        plan_type: planType,
        encrypted_openai_api_key: encryptedKey,
        privacy_accepted: formData.privacy_accepted,
        signup_code: formData.signup_code.trim(),
      });
    } catch (err) {
      setError(getErrorMessage(err, 'Registration failed. Please try again.'));
    }
  };

  return (
    <AuthShell
      wide
      title="Register your company"
      subtitle="Choose a plan and create your EuroBot owner account"
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        <PlanSelector selectedPlan={planType} onChange={setPlanType} />

        {planType === 'byok' && (
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-sunken)] p-4">
            <label
              htmlFor="openai_api_key"
              className="mb-1.5 block text-[12.5px] font-semibold"
            >
              OpenAI API key
            </label>
            <Input
              id="openai_api_key"
              name="openai_api_key"
              type="password"
              placeholder="sk-..."
              value={formData.openai_api_key}
              onChange={handleChange}
              disabled={isLoading}
              className="w-full"
            />
            <p className="mt-2 text-[11.5px] leading-[1.55] text-[var(--fg-subtle)]">
              Demo notice: EuroBot does not assume responsibility for API costs
              or usage. Your key is encrypted before submission, encrypted at
              rest, and used only for your organization. Set a spending cap in
              OpenAI before continuing.
            </p>
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
            {error}
          </div>
        )}

        <div>
          <label
            htmlFor="signup_code"
            className="mb-1.5 block text-[12.5px] font-semibold"
          >
            Signup code
          </label>
          <Input
            id="signup_code"
            name="signup_code"
            type="text"
            placeholder="Paste the code issued by EuroBot"
            value={formData.signup_code}
            onChange={handleChange}
            disabled={isLoading}
            autoComplete="off"
            className="w-full"
          />
          <p className="mt-2 text-[11.5px] text-[var(--fg-faint)]">
            EuroBot is invite-only — contact us to receive a single-use code.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="company_name"
              className="mb-1.5 block text-[12.5px] font-semibold"
            >
              Company name
            </label>
            <Input
              id="company_name"
              name="company_name"
              type="text"
              placeholder="Your Company"
              value={formData.company_name}
              onChange={handleChange}
              disabled={isLoading}
              className="w-full"
            />
          </div>

          <div>
            <label
              htmlFor="admin_email"
              className="mb-1.5 block text-[12.5px] font-semibold"
            >
              Admin email
            </label>
            <Input
              id="admin_email"
              name="admin_email"
              type="email"
              placeholder="admin@company.com"
              value={formData.admin_email}
              onChange={handleChange}
              disabled={isLoading}
              className="w-full"
            />
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="admin_password"
              className="mb-1.5 block text-[12.5px] font-semibold"
            >
              Password
            </label>
            <Input
              id="admin_password"
              name="admin_password"
              type="password"
              placeholder="At least 8 characters"
              value={formData.admin_password}
              onChange={handleChange}
              disabled={isLoading}
              className="w-full"
            />
          </div>

          <div>
            <label
              htmlFor="confirm_password"
              className="mb-1.5 block text-[12.5px] font-semibold"
            >
              Confirm password
            </label>
            <Input
              id="confirm_password"
              name="confirm_password"
              type="password"
              placeholder="Repeat password"
              value={formData.confirm_password}
              onChange={handleChange}
              disabled={isLoading}
              className="w-full"
            />
          </div>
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

        <Button type="submit" disabled={isLoading} className="w-full">
          {isLoading ? 'Creating account...' : 'Register company'}
        </Button>
      </form>

      <div className="mt-6 flex flex-wrap gap-4 text-[12.5px] text-[var(--fg-subtle)]">
        <Link href="/" className="font-semibold">
          Sign in
        </Link>
        <Link href="/register/customer" className="font-semibold">
          Customer registration
        </Link>
      </div>
    </AuthShell>
  );
}
