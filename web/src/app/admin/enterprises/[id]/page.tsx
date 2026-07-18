'use client';

import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { adminApi } from '@/api';
import {
  AdminShell,
  DeleteEnterpriseDialog,
  EnterpriseDetailPanel,
  RequireAdminAuth,
} from '@/components/admin-panel';
import { Button } from '@/components/ui';
import type { CascadeDeleteResponse, EnterpriseDetail } from '@/types';

function EnterpriseDetailContent() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;

  const [enterprise, setEnterprise] = useState<EnterpriseDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deletionResult, setDeletionResult] =
    useState<CascadeDeleteResponse | null>(null);

  const loadEnterprise = useCallback(async () => {
    if (!id) return;
    setIsLoading(true);
    setError(null);
    try {
      const data = await adminApi.getEnterprise(id);
      setEnterprise(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load enterprise.'
      );
    } finally {
      setIsLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadEnterprise();
  }, [loadEnterprise]);

  const handleDeleted = (result: CascadeDeleteResponse) => {
    setDeletionResult(result);
    setDeleteOpen(false);
    setEnterprise(null);
  };

  return (
    <AdminShell
      title={enterprise?.name ?? 'Enterprise'}
      subtitle={
        enterprise
          ? `Platform view of ${enterprise.name}'s organization.`
          : undefined
      }
    >
      <div className="mb-6">
        <Link
          href="/admin"
          className="text-sm text-indigo-300 hover:text-indigo-200"
        >
          ← Back to overview
        </Link>
      </div>

      {deletionResult && (
        <div className="mb-6 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-emerald-300">
            {deletionResult.already_deleted
              ? 'Already removed'
              : 'Cascade delete complete'}
          </h3>
          <p className="mt-2 text-sm text-slate-300">
            Enterprise{' '}
            <span className="font-mono text-xs">
              {deletionResult.enterprise_id}
            </span>{' '}
            and all dependent data have been removed.
          </p>
          {!deletionResult.already_deleted && (
            <dl className="mt-4 grid gap-2 text-xs text-slate-400 sm:grid-cols-2">
              {Object.entries(deletionResult.deleted).map(([key, count]) => (
                <div
                  key={key}
                  className="flex justify-between border-b border-emerald-500/10 py-1"
                >
                  <dt className="uppercase tracking-wider">{key}</dt>
                  <dd className="font-mono text-slate-200">{count}</dd>
                </div>
              ))}
            </dl>
          )}
          <div className="mt-5">
            <Button
              type="button"
              variant="secondary"
              onClick={() => router.push('/admin')}
              className="border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            >
              Back to overview
            </Button>
          </div>
        </div>
      )}

      {isLoading && !deletionResult && (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
          Loading enterprise...
        </div>
      )}

      {error && !isLoading && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/40 px-3 py-2 text-sm text-red-300">
          {error}
        </div>
      )}

      {enterprise && !deletionResult && (
        <div className="space-y-6">
          <EnterpriseDetailPanel enterprise={enterprise} />

          <div className="rounded-lg border border-red-900/40 bg-red-950/20 p-5">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-red-300">
              Danger zone
            </h3>
            <p className="mt-1 text-sm text-slate-400">
              Cascade delete removes this enterprise and every piece of data
              scoped to it — users, conversations, chat messages, documents,
              vector embeddings, auth tokens, and settings. Audit-trail signup
              codes are kept.
            </p>
            <div className="mt-4">
              <Button
                type="button"
                variant="danger"
                onClick={() => setDeleteOpen(true)}
              >
                Delete enterprise
              </Button>
            </div>
          </div>
        </div>
      )}

      {enterprise && (
        <DeleteEnterpriseDialog
          open={deleteOpen}
          enterpriseId={enterprise.id}
          enterpriseName={enterprise.name}
          onClose={() => setDeleteOpen(false)}
          onDeleted={handleDeleted}
        />
      )}
    </AdminShell>
  );
}

export default function EnterpriseDetailPage() {
  return (
    <RequireAdminAuth>
      <EnterpriseDetailContent />
    </RequireAdminAuth>
  );
}
