'use client';

import { useEffect, useState } from 'react';
import { orgSettingsApi, type UsageSummary } from '@/api';
import { useAuth } from '@/context';
import {
  Button,
  Card,
  CardHeader,
  Input,
  Spinner,
  labelClass,
} from '@/components/ui';
import { LanguageSettingsCard } from './LanguageSettingsCard';
import { UsageDashboard } from './UsageDashboard';

interface OrgSettingsViewProps {
  onOpenInstall?: () => void;
  onOpenTeam?: () => void;
  /** Rendered inside the tabbed Settings page, which owns the page heading. */
  embedded?: boolean;
}

export function OrgSettingsView({
  onOpenInstall,
  onOpenTeam,
  embedded = false,
}: OrgSettingsViewProps) {
  const { user } = useAuth();
  const canEdit = user?.role === 'owner' || user?.role === 'admin';
  const [title, setTitle] = useState('');
  const [savedTitle, setSavedTitle] = useState('');
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  useEffect(() => {
    const load = async () => {
      try {
        const [settings, usageData] = await Promise.all([
          orgSettingsApi.get(),
          orgSettingsApi.getUsage(),
        ]);
        setTitle(settings.title);
        setSavedTitle(settings.title);
        setUsage(usageData);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'These settings could not be loaded.'
        );
      } finally {
        setIsLoading(false);
      }
    };
    void load();
  }, []);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!title.trim() || title.trim() === savedTitle) return;
    setIsSubmitting(true);
    setError(null);
    try {
      const settings = await orgSettingsApi.updateTitle(title.trim());
      setTitle(settings.title);
      setSavedTitle(settings.title);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'That change was not saved.'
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
      {!embedded && (
        <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
          <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
            Settings
          </h1>
          <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
            Your workspace name and usage.
          </p>
        </div>
      )}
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
                <form
                  onSubmit={handleSubmit}
                  className="flex flex-col gap-4 p-5"
                >
                  {error && (
                    <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
                      {error}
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
                      onChange={(event) =>
                        canEdit && setTitle(event.target.value)
                      }
                      readOnly={!canEdit}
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
                        onClick={() => void handleCopyId()}
                      >
                        {copiedId ? 'Copied' : 'Copy'}
                      </Button>
                    </div>
                  </div>
                  {saved && (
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
              <LanguageSettingsCard canEdit={canEdit} />
              {onOpenInstall && (
                <Card className="p-5 md:hidden">
                  <h2 className="text-[15px] font-semibold">
                    Install on your site
                  </h2>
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
                <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
                  Deleting the workspace removes every conversation and
                  document. Email{' '}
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
