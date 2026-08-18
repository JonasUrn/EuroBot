'use client';

import { useCallback, useEffect, useState } from 'react';
import { adminApi } from '@/api';
import {
  AdminShell,
  CreateSignupCodeDialog,
  EnterprisesTable,
  RequireAdminAuth,
  SecurityAlertingCard,
  SignupCodeRevealCard,
  SignupCodesTable,
} from '@/components/admin-panel';
import { Button } from '@/components/ui';
import { cn } from '@/lib/cn';
import type {
  EnterpriseSummary,
  SignupCode,
  SignupCodeStatus,
  SignupCodeWithRaw,
} from '@/types';

const CODE_STATUSES: { id: SignupCodeStatus; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'Active' },
  { id: 'used', label: 'Used' },
  { id: 'expired', label: 'Expired' },
];

function CreatorDashboard() {
  const [enterprises, setEnterprises] = useState<EnterpriseSummary[]>([]);
  const [enterprisesLoading, setEnterprisesLoading] = useState(true);
  const [enterprisesError, setEnterprisesError] = useState<string | null>(null);

  const [codes, setCodes] = useState<SignupCode[]>([]);
  const [codesLoading, setCodesLoading] = useState(true);
  const [codesError, setCodesError] = useState<string | null>(null);
  const [codeFilter, setCodeFilter] = useState<SignupCodeStatus>('all');
  const [createOpen, setCreateOpen] = useState(false);
  const [revealedCode, setRevealedCode] = useState<SignupCodeWithRaw | null>(
    null
  );

  const refreshEnterprises = useCallback(async () => {
    setEnterprisesLoading(true);
    setEnterprisesError(null);
    try {
      const data = await adminApi.listEnterprises();
      setEnterprises(data);
    } catch (err) {
      setEnterprisesError(
        err instanceof Error ? err.message : 'Workspaces could not be loaded.'
      );
    } finally {
      setEnterprisesLoading(false);
    }
  }, []);

  const refreshCodes = useCallback(async (status: SignupCodeStatus) => {
    setCodesLoading(true);
    setCodesError(null);
    try {
      const data = await adminApi.listSignupCodes(status);
      setCodes(data);
    } catch (err) {
      setCodesError(
        err instanceof Error ? err.message : 'Signup codes could not be loaded.'
      );
    } finally {
      setCodesLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshEnterprises();
  }, [refreshEnterprises]);

  useEffect(() => {
    void refreshCodes(codeFilter);
  }, [codeFilter, refreshCodes]);

  const handleCodeCreated = (code: SignupCodeWithRaw) => {
    setRevealedCode(code);
    setCreateOpen(false);
    void refreshCodes(codeFilter);
  };

  const handleRevoke = async (id: string) => {
    await adminApi.revokeSignupCode(id);
    await refreshCodes(codeFilter);
  };

  const unusedCodes = codes.filter(
    (code) => !code.used_at && new Date(code.expires_at).getTime() > Date.now()
  ).length;

  return (
    <AdminShell
      title="Platform overview"
      subtitle={`${enterprises.length} workspace${enterprises.length === 1 ? '' : 's'} · ${unusedCodes} unused signup code${unusedCodes === 1 ? '' : 's'}`}
    >
      <div className="flex flex-col gap-4.5">
        {revealedCode && (
          <SignupCodeRevealCard
            code={revealedCode}
            onDismiss={() => setRevealedCode(null)}
          />
        )}

        {enterprisesError && (
          <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
            {enterprisesError}
          </p>
        )}

        <EnterprisesTable
          enterprises={enterprises}
          isLoading={enterprisesLoading}
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {CODE_STATUSES.map((status) => (
              <button
                key={status.id}
                type="button"
                onClick={() => setCodeFilter(status.id)}
                className={cn(
                  'cursor-pointer rounded-full px-3 py-1.5 text-[12px] font-semibold transition-colors',
                  codeFilter === status.id
                    ? 'bg-[var(--fg)] text-[var(--fg-inverse)]'
                    : 'bg-[var(--grey)] text-[var(--grey-deep)] hover:bg-[#E9E5DD]'
                )}
              >
                {status.label}
              </button>
            ))}
          </div>
          <Button type="button" onClick={() => setCreateOpen(true)}>
            New signup code
          </Button>
        </div>

        {codesError && (
          <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
            {codesError}
          </p>
        )}

        <SignupCodesTable
          codes={codes}
          isLoading={codesLoading}
          onRevoke={handleRevoke}
        />

        <SecurityAlertingCard />
      </div>

      <CreateSignupCodeDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={handleCodeCreated}
      />
    </AdminShell>
  );
}

export default function AdminDashboardPage() {
  return (
    <RequireAdminAuth>
      <CreatorDashboard />
    </RequireAdminAuth>
  );
}
