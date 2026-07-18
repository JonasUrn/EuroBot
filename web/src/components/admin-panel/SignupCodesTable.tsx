'use client';

import { useState } from 'react';
import type { SignupCode } from '@/types';
import { Button } from '@/components/ui';

interface SignupCodesTableProps {
  codes: SignupCode[];
  isLoading: boolean;
  onRevoke: (id: string) => Promise<void>;
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function statusLabel(code: SignupCode): {
  label: string;
  className: string;
} {
  if (code.used_at) {
    return {
      label: 'Used',
      className: 'bg-slate-800 text-slate-300',
    };
  }
  const now = Date.now();
  const expires = new Date(code.expires_at).getTime();
  if (expires <= now) {
    return {
      label: 'Expired',
      className: 'bg-red-950/50 text-red-300',
    };
  }
  return {
    label: 'Active',
    className: 'bg-emerald-950/50 text-emerald-300',
  };
}

export function SignupCodesTable({
  codes,
  isLoading,
  onRevoke,
}: SignupCodesTableProps) {
  const [revokingId, setRevokingId] = useState<string | null>(null);

  if (isLoading) {
    return (
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
        Loading signup codes...
      </div>
    );
  }

  if (codes.length === 0) {
    return (
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
        No signup codes yet.
      </div>
    );
  }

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
    <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-900">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-800 text-sm">
          <thead className="bg-slate-900/80 text-xs uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Prefix</th>
              <th className="px-4 py-3 text-left font-medium">Status</th>
              <th className="px-4 py-3 text-left font-medium">Bypass cap</th>
              <th className="px-4 py-3 text-left font-medium">Created</th>
              <th className="px-4 py-3 text-left font-medium">Expires</th>
              <th className="px-4 py-3 text-left font-medium">Used by</th>
              <th className="px-4 py-3 text-left font-medium">Notes</th>
              <th className="px-4 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {codes.map((code) => {
              const status = statusLabel(code);
              const isActive =
                !code.used_at &&
                new Date(code.expires_at).getTime() > Date.now();
              return (
                <tr key={code.id} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {code.code_prefix}…
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${status.className}`}
                    >
                      {status.label}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">
                    {code.max_active_companies_override ? 'Yes' : 'No'}
                  </td>
                  <td className="px-4 py-3 text-slate-400">
                    {formatDateTime(code.created_at)}
                    <div className="text-xs text-slate-500">
                      by {code.created_by_email}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-400">
                    {formatDateTime(code.expires_at)}
                  </td>
                  <td className="px-4 py-3 text-slate-400">
                    {code.used_for_email ?? '—'}
                    {code.used_for_enterprise_id && (
                      <div className="text-xs text-slate-500">
                        ent: {code.used_for_enterprise_id.slice(0, 8)}…
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-400">
                    {code.notes ?? '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {isActive && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRevoke(code.id)}
                        disabled={revokingId === code.id}
                        className="text-red-400 hover:bg-red-950/40 hover:text-red-300"
                      >
                        {revokingId === code.id ? 'Revoking…' : 'Revoke'}
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
