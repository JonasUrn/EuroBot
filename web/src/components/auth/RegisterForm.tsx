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
      subtitle="Choose a plan and create your Flowabot owner account"
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        <PlanSelector selectedPlan={planType} onChange={setPlanType} />

        {planType === 'byok' && (
          <div className="rounded-lg border border-[#dbe3f4] bg-[#f8fafc] p-4">
            <label
              htmlFor="openai_api_key"
              className="block text-sm font-medium text-[#1f2937]"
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
              className="mt-2 w-full"
            />
            <p className="mt-2 text-xs leading-5 text-[#64748b]">
              Demo notice: Flowabot does not assume responsibility for API costs
              or usage. Your key is encrypted before submission, encrypted at
              rest, and used only for your organization. Set a spending cap in
              OpenAI before continuing.
            </p>
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <div>
          <label
            htmlFor="signup_code"
            className="block text-sm font-medium text-[#1f2937]"
          >
            Signup code
          </label>
          <Input
            id="signup_code"
            name="signup_code"
            type="text"
            placeholder="Paste the code issued by Flowabot"
            value={formData.signup_code}
            onChange={handleChange}
            disabled={isLoading}
            autoComplete="off"
            className="mt-2 w-full"
          />
          <p className="mt-2 text-xs text-[#64748b]">
            Flowabot is invite-only — contact us to receive a single-use code.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="company_name"
              className="block text-sm font-medium text-[#1f2937]"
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
              className="mt-2 w-full"
            />
          </div>

          <div>
            <label
              htmlFor="admin_email"
              className="block text-sm font-medium text-[#1f2937]"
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
              className="mt-2 w-full"
            />
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="admin_password"
              className="block text-sm font-medium text-[#1f2937]"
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
              className="mt-2 w-full"
            />
          </div>

          <div>
            <label
              htmlFor="confirm_password"
              className="block text-sm font-medium text-[#1f2937]"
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
              className="mt-2 w-full"
            />
          </div>
        </div>

        <label className="flex items-start gap-3 rounded-lg border border-[#dbe3f4] bg-[#f8fafc] p-3 text-sm leading-5 text-[#475569]">
          <input
            type="checkbox"
            name="privacy_accepted"
            checked={formData.privacy_accepted}
            onChange={handleChange}
            className="mt-1 h-4 w-4"
          />
          <span>
            I agree to the demo disclaimer and{' '}
            <Link href="/privacy" className="font-semibold text-[#5864f2]">
              privacy policy
            </Link>
            .
          </span>
        </label>

        <Button type="submit" disabled={isLoading} className="w-full">
          {isLoading ? 'Creating account...' : 'Register company'}
        </Button>
      </form>

      <div className="mt-6 flex flex-wrap justify-center gap-4 text-sm text-[#64748b]">
        <Link href="/" className="font-medium text-[#5864f2]">
          Sign in
        </Link>
        <Link href="/register/customer" className="font-medium text-[#5864f2]">
          Customer registration
        </Link>
      </div>
    </AuthShell>
  );
}
