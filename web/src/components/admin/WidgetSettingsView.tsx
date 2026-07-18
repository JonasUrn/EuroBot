'use client';

import { useState, useEffect } from 'react';
import { useAuth } from '@/context';
import { orgSettingsApi } from '@/api';

const MAX_ORIGINS = 5;
const HTTPS_RE =
  /^https:\/\/[a-zA-Z0-9]([a-zA-Z0-9\-\.]*[a-zA-Z0-9])?(:[0-9]{1,5})?$/;

function isValidOrigin(s: string): boolean {
  return HTTPS_RE.test(s.trim().replace(/\/+$/, ''));
}

export function WidgetSettingsView() {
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

  const snippet = `<script
  src="${frontendUrl}/widget.js"
  data-backend="${backendUrl}"
  data-enterprise-id="${user?.enterprise_id ?? 'YOUR_ENTERPRISE_ID'}"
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
    setTimeout(() => setCopied(false), 2000);
  };

  const handleAddOrigin = async () => {
    const value = originInput.trim().replace(/\/+$/, '');
    setOriginError(null);

    if (!isValidOrigin(value)) {
      setOriginError(
        'Enter a valid https:// origin, e.g. https://yoursite.com'
      );
      return;
    }
    if (origins.includes(value)) {
      setOriginError('This domain is already in the list.');
      return;
    }
    if (origins.length >= MAX_ORIGINS) {
      setOriginError(`Maximum ${MAX_ORIGINS} domains allowed.`);
      return;
    }

    const next = [...origins, value];
    const success = await saveOrigins(next);
    if (success) setOriginInput('');
  };

  const handleRemoveOrigin = (origin: string) => {
    saveOrigins(origins.filter((o) => o !== origin));
  };

  const saveOrigins = async (next: string[]): Promise<boolean> => {
    setOriginSaving(true);
    setOriginError(null);
    try {
      const updated = await orgSettingsApi.setWidgetOrigins(next);
      setOrigins(updated.allowed_origins ?? []);
      return true;
    } catch (err) {
      setOriginError(err instanceof Error ? err.message : 'Failed to save');
      return false;
    } finally {
      setOriginSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#0f172a]">
          Widget settings
        </h1>
        <p className="mt-1 text-sm text-[#64748b]">
          Embed the Flowabot chat widget on any website by pasting the snippet
          below into your HTML.
        </p>
      </div>

      {/* Setup guide */}
      <div className="rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm space-y-3">
        <h2 className="text-sm font-semibold text-[#374151]">
          Getting started
        </h2>
        <p className="text-sm text-[#374151]">
          To enable the widget on your website, complete two steps:
        </p>
        <ol className="list-decimal pl-5 space-y-2 text-sm text-[#374151]">
          <li>
            <span className="font-medium">Add your site domain</span> to the
            allowed domains list below. This authorises your website to
            communicate with the Flowabot backend (CORS). Use the exact origin,
            e.g.{' '}
            <code className="rounded bg-[#f1f5ff] px-1 py-0.5 font-mono text-xs text-[#5864f2]">
              https://yoursite.com
            </code>
            .
          </li>
          <li>
            <span className="font-medium">Paste the embed snippet</span> into
            your HTML just before the closing{' '}
            <code className="rounded bg-[#dbeafe] px-1 py-0.5 font-mono text-xs">
              &lt;/body&gt;
            </code>{' '}
            tag.
          </li>
        </ol>
      </div>

      {/* Allowed domains */}
      <div className="rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm space-y-4">
        <div>
          <h2 className="text-sm font-semibold text-[#374151]">
            Allowed domains
          </h2>
          <p className="mt-1 text-xs text-[#64748b]">
            Only websites listed here can load the widget. Supports up to{' '}
            {MAX_ORIGINS} domains. Use the full{' '}
            <code className="font-mono">https://</code> origin without a
            trailing slash.
          </p>
        </div>

        {originsLoading ? (
          <div className="h-8 animate-pulse rounded bg-[#f1f5f9]" />
        ) : (
          <ul className="space-y-2">
            {origins.length === 0 && (
              <li className="text-sm text-[#94a3b8]">No domains added yet.</li>
            )}
            {origins.map((origin) => (
              <li
                key={origin}
                className="flex items-center justify-between rounded-lg border border-[#e2e8f0] bg-[#f8faff] px-3 py-2"
              >
                <span className="font-mono text-xs text-[#1e293b]">
                  {origin}
                </span>
                {canEdit && (
                  <button
                    type="button"
                    onClick={() => handleRemoveOrigin(origin)}
                    disabled={originSaving}
                    className="ml-3 text-xs text-[#ef4444] hover:text-[#b91c1c] disabled:opacity-50"
                  >
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {canEdit && (
          <div className="space-y-2">
            <div className="flex gap-2">
              <input
                type="text"
                value={originInput}
                onChange={(e) => {
                  setOriginInput(e.target.value);
                  setOriginError(null);
                }}
                onKeyDown={(e) => e.key === 'Enter' && handleAddOrigin()}
                placeholder="https://yoursite.com"
                disabled={originSaving || origins.length >= MAX_ORIGINS}
                className="flex-1 rounded-lg border border-[#dce3f3] bg-white px-3 py-2 text-sm text-[#1f2937] placeholder:text-[#9ca3af] focus:border-[#5864f2] focus:outline-none focus:ring-1 focus:ring-[#5864f2] disabled:cursor-not-allowed disabled:opacity-60"
              />
              <button
                type="button"
                onClick={handleAddOrigin}
                disabled={
                  originSaving ||
                  !originInput.trim() ||
                  origins.length >= MAX_ORIGINS
                }
                className="rounded-lg bg-[#5864f2] px-4 py-2 text-sm font-medium text-white hover:bg-[#4a55e0] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {originSaving ? 'Saving…' : 'Add'}
              </button>
            </div>
            {originError && (
              <p className="text-xs text-[#ef4444]">{originError}</p>
            )}
          </div>
        )}
      </div>

      {/* Embed snippet */}
      <div className="rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#374151]">
            Embed snippet
          </h2>
          <button
            type="button"
            onClick={handleCopy}
            className="flex items-center gap-1.5 rounded-lg border border-[#dbe3f4] bg-[#f8faff] px-3 py-1.5 text-xs font-medium text-[#5864f2] transition-colors hover:bg-[#eef1ff]"
          >
            {copied ? (
              <>
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="13"
                  height="13"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                Copied
              </>
            ) : (
              <>
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="13"
                  height="13"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                </svg>
                Copy
              </>
            )}
          </button>
        </div>

        <pre className="overflow-x-auto rounded-lg bg-[#f1f5ff] p-4 text-xs leading-relaxed text-[#1e293b] select-all">
          {snippet}
        </pre>
      </div>

      {/* Attributes table */}
      <div className="rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm space-y-3">
        <h2 className="text-sm font-semibold text-[#374151]">Attributes</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-[#edf0f6] text-left text-xs font-semibold uppercase tracking-wide text-[#94a3b8]">
              <th className="pb-2 pr-4">Attribute</th>
              <th className="pb-2 pr-4">Required</th>
              <th className="pb-2">Description</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#f1f5f9]">
            {[
              {
                attr: 'src',
                required: 'Yes',
                desc: 'URL to the widget.js file hosted on your Flowabot deployment.',
              },
              {
                attr: 'data-backend',
                required: 'Yes',
                desc: 'Base URL of the Flowabot backend API.',
              },
              {
                attr: 'data-enterprise-id',
                required: 'Yes',
                desc: 'Your organisation ID. Conversations are automatically scoped to this organisation.',
              },
            ].map((row) => (
              <tr key={row.attr}>
                <td className="py-2.5 pr-4 font-mono text-xs text-[#5864f2]">
                  {row.attr}
                </td>
                <td className="py-2.5 pr-4 text-xs text-[#64748b]">
                  {row.required}
                </td>
                <td className="py-2.5 text-xs text-[#374151]">{row.desc}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="rounded-xl border border-[#bfdbfe] bg-[#eff6ff] p-4 text-sm text-[#1d4ed8]">
        Place the snippet just before the closing{' '}
        <code className="rounded bg-[#dbeafe] px-1 py-0.5 font-mono text-xs">
          &lt;/body&gt;
        </code>{' '}
        tag. The widget loads asynchronously and does not block page rendering.
      </div>
    </div>
  );
}
