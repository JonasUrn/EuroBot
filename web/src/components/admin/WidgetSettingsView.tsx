'use client';

import { useState, useEffect } from 'react';
import { useAuth } from '@/context';
import { orgSettingsApi } from '@/api';
import { Button, Card, CardHeader, Input } from '@/components/ui';

const MAX_ORIGINS = 5;
const HTTPS_RE =
  /^https:\/\/[a-zA-Z0-9]([a-zA-Z0-9\-\.]*[a-zA-Z0-9])?(:[0-9]{1,5})?$/;

function isValidOrigin(s: string): boolean {
  return HTTPS_RE.test(s.trim().replace(/\/+$/, ''));
}

const ATTRIBUTES = [
  {
    name: 'src',
    desc: 'Where the chat code lives. Leave it exactly as shown.',
  },
  { name: 'data-backend', desc: 'The EuroBot server your chat talks to.' },
  {
    name: 'data-enterprise-id',
    desc: 'Your workspace ID, so messages land in your inbox.',
  },
];

function Step({
  number,
  title,
  children,
  aside,
}: {
  number: number;
  title: string;
  children: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <Card className="flex gap-4 p-5">
      <div className="grid h-[26px] w-[26px] shrink-0 place-items-center rounded-full bg-[var(--indigo-tint)] font-mono text-[12px] font-medium text-[var(--indigo-deep)]">
        {number}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-3.5">
          <h2 className="text-[15px] font-semibold">{title}</h2>
          {aside}
        </div>
        {children}
      </div>
    </Card>
  );
}

interface WidgetSettingsViewProps {
  /** Rendered inside the tabbed Settings page, which owns the page heading. */
  embedded?: boolean;
}

export function WidgetSettingsView({
  embedded = false,
}: WidgetSettingsViewProps = {}) {
  const { user } = useAuth();
  const canEdit = user?.role === 'owner' || user?.role === 'admin';

  const [copied, setCopied] = useState(false);
  const [origins, setOrigins] = useState<string[]>([]);
  const [originsLoading, setOriginsLoading] = useState(true);
  const [originInput, setOriginInput] = useState('');
  const [originError, setOriginError] = useState<string | null>(null);
  const [originSaving, setOriginSaving] = useState(false);

  const backendUrl =
    typeof window !== 'undefined'
      ? (process.env.NEXT_PUBLIC_API_URL ?? window.location.origin)
      : '';

  const frontendUrl =
    typeof window !== 'undefined'
      ? window.location.origin
      : 'https://your-domain.com';

  const enterpriseId = user?.enterprise_id ?? 'YOUR_WORKSPACE_ID';

  const snippet = `<!-- EuroBot chat -->
<script
  src="${frontendUrl}/widget.js"
  data-backend="${backendUrl}"
  data-enterprise-id="${enterpriseId}"
></script>`;

  useEffect(() => {
    orgSettingsApi
      .get()
      .then((data) => setOrigins(data.allowed_origins ?? []))
      .catch(() => setOrigins([]))
      .finally(() => setOriginsLoading(false));
  }, []);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(snippet);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const saveOrigins = async (next: string[]): Promise<boolean> => {
    setOriginSaving(true);
    setOriginError(null);
    try {
      const updated = await orgSettingsApi.setWidgetOrigins(next);
      setOrigins(updated.allowed_origins ?? []);
      return true;
    } catch (err) {
      setOriginError(
        err instanceof Error ? err.message : 'That change was not saved.'
      );
      return false;
    } finally {
      setOriginSaving(false);
    }
  };

  const handleAddOrigin = async () => {
    const value = originInput.trim().replace(/\/+$/, '');
    setOriginError(null);

    if (!isValidOrigin(value)) {
      setOriginError(
        'Start with https:// and leave off the trailing slash, e.g. https://yoursite.com'
      );
      return;
    }
    if (origins.includes(value)) {
      setOriginError('That address is already on the list.');
      return;
    }
    if (origins.length >= MAX_ORIGINS) {
      setOriginError(`You can list up to ${MAX_ORIGINS} addresses.`);
      return;
    }

    const success = await saveOrigins([...origins, value]);
    if (success) setOriginInput('');
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Suppressed when embedded in the tabbed Settings page, which supplies
          its own heading — two stacked page titles read as a broken layout. */}
      {!embedded && (
        <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
          <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
            Install on your site
          </h1>
          <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
            Two steps. Ten minutes. Your web person can do this once and never
            again.
          </p>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto px-6 pt-6 pb-12 md:px-7">
        <div className="flex max-w-[720px] flex-col gap-4.5">
          <Step number={1} title="Tell us which websites may use the chat">
            <p className="mt-1.5 text-[13px] leading-[1.6] text-[var(--fg-muted)]">
              Only the addresses listed here can load your chat. Up to{' '}
              {MAX_ORIGINS}, each starting with{' '}
              <span className="font-mono text-[12px]">https://</span> and no
              slash at the end.
            </p>

            <div className="mt-3.5 flex flex-col gap-2">
              {originsLoading ? (
                <div className="h-10 animate-pulse rounded-xl bg-[var(--bg-sunken)]" />
              ) : origins.length === 0 ? (
                <p className="text-[12.5px] text-[var(--fg-faint)]">
                  No addresses yet — the chat will not load anywhere until you
                  add one.
                </p>
              ) : (
                origins.map((origin) => (
                  <div
                    key={origin}
                    className="flex items-center gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--bg-sunken)] px-3.5 py-2.5"
                  >
                    <span className="h-[7px] w-[7px] shrink-0 rounded-full bg-[var(--sage-dot)]" />
                    <span className="min-w-0 flex-1 truncate font-mono text-[12px]">
                      {origin}
                    </span>
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() =>
                          void saveOrigins(origins.filter((o) => o !== origin))
                        }
                        disabled={originSaving}
                        className="shrink-0 cursor-pointer rounded-lg px-1.5 py-1 text-[12px] font-semibold text-[var(--clay-deep)] transition-colors hover:bg-[var(--clay)] disabled:opacity-50"
                      >
                        Remove
                      </button>
                    )}
                  </div>
                ))
              )}

              {canEdit && (
                <>
                  <div className="flex gap-2">
                    <Input
                      value={originInput}
                      onChange={(e) => {
                        setOriginInput(e.target.value);
                        setOriginError(null);
                      }}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') void handleAddOrigin();
                      }}
                      placeholder="https://yoursite.com"
                      disabled={originSaving || origins.length >= MAX_ORIGINS}
                      className="font-mono text-[12px]"
                    />
                    <Button
                      variant="secondary"
                      onClick={() => void handleAddOrigin()}
                      disabled={
                        originSaving ||
                        !originInput.trim() ||
                        origins.length >= MAX_ORIGINS
                      }
                    >
                      {originSaving ? 'Saving…' : 'Add'}
                    </Button>
                  </div>
                  {originError && (
                    <p className="text-[12px] text-[var(--clay-deep)]">
                      {originError}
                    </p>
                  )}
                </>
              )}
            </div>
          </Step>

          <Step
            number={2}
            title="Paste this into your site"
            aside={
              <Button variant="secondary" size="sm" onClick={handleCopy}>
                {copied ? 'Copied' : 'Copy snippet'}
              </Button>
            }
          >
            <p className="mt-1.5 text-[13px] leading-[1.6] text-[var(--fg-muted)]">
              Just before the closing{' '}
              <span className="font-mono text-[12px]">&lt;/body&gt;</span> tag.
              It loads in the background and will not slow your pages down.
            </p>
            <pre className="mt-3.5 overflow-x-auto rounded-2xl bg-[var(--fg)] px-4.5 py-4 font-mono text-[12px] leading-[1.75] text-[#E8E3DA] select-all">
              {snippet}
            </pre>
          </Step>

          <Card>
            <CardHeader
              title="What each line means"
              subtitle="For whoever installs it — all three are required."
            />
            {ATTRIBUTES.map((attr) => (
              <div
                key={attr.name}
                className="grid grid-cols-[150px_minmax(0,1fr)] gap-4 border-b border-[var(--border-soft)] px-5 py-3 last:border-b-0"
              >
                <span className="font-mono text-[12px] text-[var(--indigo-deep)]">
                  {attr.name}
                </span>
                <span className="text-[12.5px] leading-[1.6] text-[var(--fg-muted)]">
                  {attr.desc}
                </span>
              </div>
            ))}
          </Card>

          {origins.length > 0 && (
            <div className="flex items-center gap-3 rounded-2xl bg-[var(--sage)] px-4.5 py-3.5">
              <span className="h-2 w-2 shrink-0 rounded-full bg-[var(--sage-dot)]" />
              <p className="text-[13px] text-[#41573D]">
                Your chat is allowed to run on{' '}
                <span className="font-mono text-[12px]">
                  {origins[0].replace(/^https?:\/\//, '')}
                </span>
                {origins.length > 1 &&
                  ` and ${origins.length - 1} more ${origins.length === 2 ? 'address' : 'addresses'}`}
                .
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
