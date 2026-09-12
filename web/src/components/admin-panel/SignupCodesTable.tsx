'use client';

import { useState } from 'react';
import { Badge, Card, CardHeader } from '@/components/ui';
import type { SignupCode } from '@/types';

interface SignupCodesTableProps {
  codes: SignupCode[];
  isLoading: boolean;
  onRevoke: (id: string) => Promise<void>;
}

const COLUMNS =
  'grid-cols-[minmax(0,1fr)_110px_150px_150px_minmax(0,1fr)_96px]';

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return iso;
  }
}

function status(code: SignupCode): {
  label: string;
  variant: 'sage' | 'neutral' | 'clay';
} {
  if (code.used_at) return { label: 'Used', variant: 'neutral' };
  if (new Date(code.expires_at).getTime() <= Date.now())
    return { label: 'Expired', variant: 'clay' };
  return { label: 'Active', variant: 'sage' };
}

function HeadCell({
  children,
  align = 'left',
}: {
  children: React.ReactNode;
  align?: 'left' | 'right';
}) {
  return (
    <span
      className={`font-mono text-[9.5px] tracking-[0.1em] text-[var(--fg-faint)] uppercase ${
        align === 'right' ? 'text-right' : ''
      }`}
    >
      {children}
    </span>
  );
}

export function SignupCodesTable({
  codes,
  isLoading,
  onRevoke,
}: SignupCodesTableProps) {
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const handleRevoke = async (id: string) => {
    const confirmed = window.confirm(
      'Revoke this code? It will no longer be redeemable.'
    );
    if (!confirmed) return;
    setRevokingId(id);
    try {
      await onRevoke(id);
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <Card>
      <CardHeader
        title="Signup codes"
        subtitle="Each code creates one workspace on the plan it was issued for."
      />

      {isLoading ? (
        <p className="p-8 text-center text-[13px] text-[var(--fg-subtle)]">
          Loading signup codes…
        </p>
      ) : codes.length === 0 ? (
        <p className="p-8 text-center text-[13px] text-[var(--fg-subtle)]">
          No signup codes yet.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <div className="min-w-[860px]">
            <div
              className={`grid ${COLUMNS} gap-3.5 border-b border-[var(--border-soft)] bg-[var(--bg-sunken)] px-5 py-3`}
            >
              <HeadCell>Code</HeadCell>
              <HeadCell>Status</HeadCell>
              <HeadCell>Created</HeadCell>
              <HeadCell>Expires</HeadCell>
              <HeadCell>Used by</HeadCell>
              <HeadCell align="right">&nbsp;</HeadCell>
            </div>

            {codes.map((code) => {
              const codeStatus = status(code);
              const isActive =
                !code.used_at &&
                new Date(code.expires_at).getTime() > Date.now();
              return (
                <div
                  key={code.id}
                  className={`grid ${COLUMNS} items-center gap-3.5 border-b border-[var(--border-soft)] px-5 py-3.5 transition-colors last:border-b-0 hover:bg-[var(--bg-sunken)]`}
                >
                  <div className="min-w-0">
                    <span className="font-mono text-[12.5px] tracking-[0.04em]">
                      {code.code_prefix}…
                    </span>
                    {code.notes && (
                      <p className="mt-0.5 truncate text-[11px] text-[var(--fg-faint)]">
                        {code.notes}
                      </p>
                    )}
                  </div>
                  <span>
                    <Badge variant={codeStatus.variant}>
                      {codeStatus.label}
                    </Badge>
                  </span>
                  <div className="min-w-0">
                    <p className="text-[12px] text-[var(--fg-subtle)]">
                      {formatDateTime(code.created_at)}
                    </p>
                    <p className="mt-0.5 truncate font-mono text-[10.5px] text-[var(--fg-faint)]">
                      {code.created_by_email}
                    </p>
                  </div>
                  <span className="text-[12px] text-[var(--fg-subtle)]">
                    {formatDateTime(code.expires_at)}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-[12px] text-[var(--fg-subtle)]">
                      {code.used_for_email ?? '—'}
                    </p>
                    {code.used_for_enterprise_id && (
                      <p className="mt-0.5 truncate font-mono text-[10.5px] text-[var(--fg-faint)]">
                        {code.used_for_enterprise_id}
                      </p>
                    )}
                  </div>
                  <span className="text-right">
                    {isActive && (
                      <button
                        type="button"
                        onClick={() => void handleRevoke(code.id)}
                        disabled={revokingId === code.id}
                        className="cursor-pointer rounded-lg px-2 py-1 text-[12px] font-semibold text-[var(--clay-deep)] transition-colors hover:bg-[var(--clay)] disabled:opacity-50"
                      >
                        {revokingId === code.id ? 'Revoking…' : 'Revoke'}
                      </button>
                    )}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </Card>
  );
}
