'use client';

import { useCallback, useEffect, useState } from 'react';
import { adminApi } from '@/api';
import {
  AdminShell,
  CreateSignupCodeDialog,
  EnterprisesTable,
  RequireAdminAuth,
  SignupCodeRevealCard,
  SignupCodesTable,
} from '@/components/admin-panel';
import { Button } from '@/components/ui';
import type {
  EnterpriseSummary,
  SignupCode,
  SignupCodeStatus,
  SignupCodeWithRaw,
} from '@/types';

type Tab = 'enterprises' | 'codes';

const TAB_LABELS: { id: Tab; label: string }[] = [
  { id: 'enterprises', label: 'Enterprises' },
  { id: 'codes', label: 'Signup codes' },
];

const CODE_STATUSES: { id: SignupCodeStatus; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'Active' },
  { id: 'used', label: 'Used' },
  { id: 'expired', label: 'Expired' },
];

function AdminDashboard() {
  const [tab, setTab] = useState<Tab>('enterprises');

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
        err instanceof Error ? err.message : 'Failed to load enterprises.'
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
        err instanceof Error ? err.message : 'Failed to load signup codes.'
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

  return (
    <AdminShell
      title="Platform overview"
      subtitle="Monitor organizations, issue signup codes, and cascade-delete when needed."
    >
      <div className="mb-6 flex items-center gap-2 border-b border-slate-800">
        {TAB_LABELS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`border-b-2 px-4 py-2 text-sm font-medium transition-colors ${
              tab === item.id
                ? 'border-indigo-400 text-indigo-300'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'enterprises' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">
              {enterprises.length} organization
              {enterprises.length === 1 ? '' : 's'} on the platform
            </p>
            <Button
              type="button"
              variant="secondary"
              onClick={refreshEnterprises}
              className="border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            >
              Refresh
            </Button>
          </div>
          {enterprisesError && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/40 px-3 py-2 text-sm text-red-300">
              {enterprisesError}
            </div>
          )}
          <EnterprisesTable
            enterprises={enterprises}
            isLoading={enterprisesLoading}
          />
        </div>
      )}

      {tab === 'codes' && (
        <div className="space-y-4">
          {revealedCode && (
            <SignupCodeRevealCard
              code={revealedCode}
              onDismiss={() => setRevealedCode(null)}
            />
          )}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {CODE_STATUSES.map((status) => (
                <button
                  key={status.id}
                  type="button"
                  onClick={() => setCodeFilter(status.id)}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                    codeFilter === status.id
                      ? 'bg-indigo-500/20 text-indigo-300'
                      : 'bg-slate-900 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {status.label}
                </button>
              ))}
            </div>
            <Button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="bg-indigo-500 hover:bg-indigo-400"
            >
              Generate code
            </Button>
          </div>
          {codesError && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/40 px-3 py-2 text-sm text-red-300">
              {codesError}
            </div>
          )}
          <SignupCodesTable
            codes={codes}
            isLoading={codesLoading}
            onRevoke={handleRevoke}
          />
        </div>
      )}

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
      <AdminDashboard />
    </RequireAdminAuth>
  );
}
