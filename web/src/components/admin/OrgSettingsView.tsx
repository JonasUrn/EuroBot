'use client';

import { useState, useEffect } from 'react';
import { useAuth } from '@/context';
import { orgSettingsApi, securityApi, type UsageSummary } from '@/api';
import { Spinner } from '@/components/ui';
import { encryptWithPublicKey } from '@/lib';
import { UsageDashboard } from './UsageDashboard';

const inputClass =
  'w-full rounded-lg border border-[#dce3f3] bg-white px-3 py-2 text-sm text-[#1f2937] placeholder:text-[#9ca3af] focus:border-[#5864f2] focus:outline-none focus:ring-1 focus:ring-[#5864f2] transition-colors';

const labelClass = 'block text-sm font-medium text-[#374151] mb-1';

export function OrgSettingsView() {
  const { user } = useAuth();
  const canEdit = user?.role === 'owner' || user?.role === 'admin';

  const [title, setTitle] = useState('');
  const [savedTitle, setSavedTitle] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [apiKey, setApiKey] = useState('');
  const [keyStatus, setKeyStatus] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setIsLoading(true);
      setFetchError(null);
      try {
        const data = await orgSettingsApi.get();
        const usageData = await orgSettingsApi.getUsage();
        setTitle(data.title);
        setSavedTitle(data.title);
        setUsage(usageData);
      } catch (err) {
        setFetchError(
          err instanceof Error ? err.message : 'Failed to load settings'
        );
      } finally {
        setIsLoading(false);
      }
    };
    load();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || title.trim() === savedTitle) return;
    setIsSubmitting(true);
    setSaveError(null);
    setSaveSuccess(false);
    try {
      const data = await orgSettingsApi.updateTitle(title.trim());
      setSavedTitle(data.title);
      setTitle(data.title);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to save';
      try {
        const parsed = JSON.parse(msg);
        setSaveError(parsed.detail ?? msg);
      } catch {
        setSaveError(msg);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleApiKeySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey.trim()) return;
    setSaveError(null);
    setKeyStatus(null);
    setIsSubmitting(true);
    try {
      const { public_key } = await securityApi.getPublicKey();
      const encrypted = await encryptWithPublicKey(apiKey.trim(), public_key);
      await orgSettingsApi.setApiKey(encrypted);
      const usageData = await orgSettingsApi.getUsage();
      setUsage(usageData);
      setApiKey('');
      setKeyStatus(
        'API key updated. It is encrypted and used only for this organization.'
      );
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : 'Failed to update API key'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto">
        <div className="grid max-w-5xl gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(360px,440px)]">
          {/* Organization title card */}
          <div className="rounded-xl border border-[#dbe3f4] bg-white shadow-sm overflow-hidden">
            <div className="border-b border-[#e5e7eb] bg-[#f8faff] px-5 py-4">
              <h3 className="text-lg font-semibold text-[#1f2937]">
                Organization Settings
              </h3>
              <p className="mt-0.5 text-sm text-[#6b7280]">
                Manage your organization&apos;s display name
              </p>
            </div>

            <div className="p-5">
              {isLoading ? (
                <div className="flex items-center justify-center h-24">
                  <Spinner />
                </div>
              ) : fetchError ? (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
                  {fetchError}
                </div>
              ) : (
                <form onSubmit={handleSubmit} className="flex flex-col gap-4">
                  {/* Read-only org ID */}
                  <div>
                    <label className={labelClass}>Organization ID</label>
                    <div className="flex items-center gap-2">
                      <input
                        readOnly
                        value={user?.enterprise_id ?? ''}
                        className={`${inputClass} cursor-default select-all bg-[#f9fafb] text-[#6b7280]`}
                      />
                    </div>
                    <p className="mt-1 text-xs text-[#9ca3af]">
                      This ID is permanent and cannot be changed.
                    </p>
                  </div>

                  {/* Title — editable for admin/owner, read-only for employee */}
                  <div>
                    <label htmlFor="org-title" className={labelClass}>
                      Organization title
                    </label>
                    <input
                      id="org-title"
                      type="text"
                      value={title}
                      onChange={(e) => canEdit && setTitle(e.target.value)}
                      readOnly={!canEdit}
                      placeholder="Your organization name"
                      maxLength={100}
                      required
                      className={`${inputClass} ${!canEdit ? 'cursor-default bg-[#f9fafb] text-[#6b7280]' : ''}`}
                    />
                  </div>

                  {saveError && (
                    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
                      {saveError}
                    </div>
                  )}

                  {saveSuccess && (
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
                      Title updated successfully.
                    </div>
                  )}

                  {canEdit && (
                    <button
                      type="submit"
                      disabled={
                        isSubmitting ||
                        !title.trim() ||
                        title.trim() === savedTitle
                      }
                      className="mt-1 flex w-full items-center justify-center gap-2 rounded-lg bg-[#5864f2] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#4a55e0] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {isSubmitting ? (
                        <>
                          <Spinner size="sm" />
                          Saving...
                        </>
                      ) : (
                        'Save changes'
                      )}
                    </button>
                  )}
                </form>
              )}
            </div>
          </div>
          <div className="space-y-5">
            {usage && <UsageDashboard usage={usage} />}
            {usage?.plan_type === 'byok' && canEdit && (
              <div className="rounded-lg border border-[#dbe3f4] bg-white shadow-sm">
                <div className="border-b border-[#e5e7eb] px-5 py-4">
                  <h3 className="text-lg font-semibold text-[#111827]">
                    OpenAI API key
                  </h3>
                  <p className="mt-1 text-sm text-[#64748b]">
                    Demo notice: Flowabot does not assume responsibility for API
                    costs or usage. Your key is encrypted and used only for this
                    organization. Set a spending cap in OpenAI before
                    continuing.
                  </p>
                </div>
                <form onSubmit={handleApiKeySubmit} className="space-y-3 p-5">
                  <div className="rounded-lg border border-[#dbe3f4] bg-[#f8fafc] px-3 py-2 text-sm text-[#475569]">
                    Status:{' '}
                    {usage.has_openai_key ? 'key saved' : 'no key saved'}
                  </div>
                  <input
                    type="password"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder="sk-..."
                    className={inputClass}
                  />
                  {keyStatus && (
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
                      {keyStatus}
                    </div>
                  )}
                  <button
                    type="submit"
                    disabled={isSubmitting || !apiKey.trim()}
                    className="flex w-full items-center justify-center rounded-lg bg-[#1f2937] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#111827] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {isSubmitting ? 'Saving...' : 'Save encrypted key'}
                  </button>
                </form>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
