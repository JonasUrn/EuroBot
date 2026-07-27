'use client';

import { useState, useEffect } from 'react';
import { useAuth } from '@/context';
import { orgSettingsApi, securityApi, type UsageSummary } from '@/api';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Input,
  Spinner,
  labelClass,
} from '@/components/ui';
import { encryptWithPublicKey } from '@/lib';
import { UsageDashboard } from './UsageDashboard';

interface OrgSettingsViewProps {
  /** Small screens fold "Install on your site" and "Team" into this page. */
  onOpenInstall?: () => void;
  onOpenTeam?: () => void;
}

export function OrgSettingsView({
  onOpenInstall,
  onOpenTeam,
}: OrgSettingsViewProps) {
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
  const [copiedId, setCopiedId] = useState(false);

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
          err instanceof Error
            ? err.message
            : 'These settings could not be loaded.'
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
      const msg =
        err instanceof Error ? err.message : 'That change was not saved.';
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
      setUsage(await orgSettingsApi.getUsage());
      setApiKey('');
      setKeyStatus('Key saved. It is encrypted and used only here.');
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : 'That key could not be saved.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRemoveKey = async () => {
    if (!confirm('Remove your OpenAI key? The bot will stop replying.')) return;
    setIsSubmitting(true);
    setSaveError(null);
    setKeyStatus(null);
    try {
      await orgSettingsApi.removeApiKey();
      setUsage(await orgSettingsApi.getUsage());
      setKeyStatus('Key removed.');
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : 'That key could not be removed.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCopyId = async () => {
    await navigator.clipboard.writeText(user?.enterprise_id ?? '');
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 1800);
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
        <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
          Settings
        </h1>
        <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
          Your workspace name, your plan and your OpenAI key.
        </p>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 pt-6 pb-12 md:px-7">
        {isLoading ? (
          <div className="flex h-40 items-center justify-center">
            <Spinner size="lg" className="text-[var(--fg-faint)]" />
          </div>
        ) : (
          <div className="grid max-w-[1080px] gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(340px,400px)]">
            <div className="flex flex-col gap-4.5">
              <Card>
                <CardHeader
                  title="Workspace"
                  subtitle="Customers see this name at the top of the chat."
                />
                <form onSubmit={handleSubmit} className="flex flex-col gap-4 p-5">
                  {fetchError && (
                    <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
                      {fetchError}
                    </p>
                  )}

                  <div>
                    <label htmlFor="org-title" className={labelClass}>
                      Company name
                    </label>
                    <Input
                      id="org-title"
                      type="text"
                      value={title}
                      onChange={(e) => canEdit && setTitle(e.target.value)}
                      readOnly={!canEdit}
                      placeholder="Your company name"
                      maxLength={100}
                      required
                    />
                  </div>

                  <div>
                    <span className={labelClass}>Workspace ID</span>
                    <div className="flex items-center gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--bg-sunken)] px-3 py-2.5">
                      <span className="min-w-0 flex-1 truncate font-mono text-[12px] text-[var(--fg-muted)] select-all">
                        {user?.enterprise_id ?? ''}
                      </span>
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={handleCopyId}
                      >
                        {copiedId ? 'Copied' : 'Copy'}
                      </Button>
                    </div>
                    <p className="mt-1.5 text-[11.5px] text-[var(--fg-faint)]">
                      Permanent. Your installer may ask for it.
                    </p>
                  </div>

                  {saveError && (
                    <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
                      {saveError}
                    </p>
                  )}
                  {saveSuccess && (
                    <p className="rounded-xl bg-[var(--sage)] px-3.5 py-3 text-[12.5px] text-[#41573D]">
                      Saved.
                    </p>
                  )}

                  {canEdit && (
                    <div className="flex justify-end">
                      <Button
                        type="submit"
                        isLoading={isSubmitting}
                        disabled={
                          isSubmitting ||
                          !title.trim() ||
                          title.trim() === savedTitle
                        }
                      >
                        Save changes
                      </Button>
                    </div>
                  )}
                </form>
              </Card>

              {usage?.plan_type === 'byok' && canEdit && (
                <Card>
                  <div className="border-b border-[var(--border-soft)] px-5 py-4">
                    <div className="flex items-center gap-2.5">
                      <h2 className="text-[15px] font-semibold">OpenAI key</h2>
                      <Badge variant={usage.has_openai_key ? 'sage' : 'amber'}>
                        {usage.has_openai_key ? 'Saved' : 'Not set'}
                      </Badge>
                    </div>
                    <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
                      Stored encrypted and used only for this workspace. Set a
                      spending cap in your OpenAI account before you go live —
                      EuroBot cannot limit charges on your key.
                    </p>
                  </div>
                  <form
                    onSubmit={handleApiKeySubmit}
                    className="flex flex-col gap-3 p-5"
                  >
                    <Input
                      type="password"
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder={
                        usage.has_openai_key ? 'sk-••••••••••••' : 'sk-…'
                      }
                      className="font-mono text-[12.5px]"
                    />
                    {keyStatus && (
                      <p className="rounded-xl bg-[var(--sage)] px-3.5 py-3 text-[12.5px] text-[#41573D]">
                        {keyStatus}
                      </p>
                    )}
                    <div className="flex justify-end gap-2">
                      {usage.has_openai_key && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void handleRemoveKey()}
                          disabled={isSubmitting}
                        >
                          Remove key
                        </Button>
                      )}
                      <Button
                        type="submit"
                        isLoading={isSubmitting}
                        disabled={isSubmitting || !apiKey.trim()}
                      >
                        {usage.has_openai_key ? 'Replace key' : 'Save key'}
                      </Button>
                    </div>
                  </form>
                </Card>
              )}

              {/* On small screens these two sections have no tab of their
                  own, so they are reached from here. */}
              {onOpenInstall && (
                <Card className="p-5 md:hidden">
                  <h2 className="text-[15px] font-semibold">
                    Install on your site
                  </h2>
                  <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
                    Allowed websites and the snippet your web person pastes in.
                  </p>
                  <Button
                    variant="secondary"
                    size="sm"
                    className="mt-3.5"
                    onClick={onOpenInstall}
                  >
                    Open setup
                  </Button>
                </Card>
              )}

              {onOpenTeam && (
                <Card className="p-5 md:hidden">
                  <h2 className="text-[15px] font-semibold">Team</h2>
                  <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
                    Who can read conversations and reply to customers.
                  </p>
                  <Button
                    variant="secondary"
                    size="sm"
                    className="mt-3.5"
                    onClick={onOpenTeam}
                  >
                    Open team
                  </Button>
                </Card>
              )}
            </div>

            <div className="flex flex-col gap-4.5">
              {usage && <UsageDashboard usage={usage} />}

              <Card className="p-5">
                <h2 className="text-[15px] font-semibold">Closing down</h2>
                <p className="mt-1.5 mb-3.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
                  Deleting the workspace removes every conversation and
                  document, and cannot be undone. Email{' '}
                  <a
                    href={`mailto:${usage?.contact_email ?? 'hello@eurobot.io'}`}
                    className="font-semibold"
                  >
                    {usage?.contact_email ?? 'hello@eurobot.io'}
                  </a>{' '}
                  from the owner address and we will do it for you.
                </p>
              </Card>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
