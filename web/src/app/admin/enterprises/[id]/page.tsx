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
import { Button, Card, Eyebrow } from '@/components/ui';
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
        err instanceof Error
          ? err.message
          : 'That workspace could not be loaded.'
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
      title={enterprise?.name ?? 'Workspace'}
      subtitle={
        enterprise
          ? `Platform view of ${enterprise.name}.`
          : 'Platform view of one workspace.'
      }
    >
      <div className="mb-4.5">
        <Link href="/admin" className="text-[12.5px] font-semibold">
          ← Back to overview
        </Link>
      </div>

      {deletionResult && (
        <Card className="mb-4.5 bg-[var(--sage)] p-5">
          <h3 className="text-[15px] font-semibold text-[#41573D]">
            {deletionResult.already_deleted
              ? 'Already removed'
              : 'Everything has been deleted'}
          </h3>
          <p className="mt-2 text-[12.5px] leading-[1.6] text-[#41573D]">
            Workspace{' '}
            <span className="font-mono text-[11.5px]">
              {deletionResult.enterprise_id}
            </span>{' '}
            and all of its data are gone.
          </p>
          {!deletionResult.already_deleted && (
            <dl className="mt-4 grid gap-1.5 sm:grid-cols-2">
              {Object.entries(deletionResult.deleted).map(([key, count]) => (
                <div
                  key={key}
                  className="flex justify-between gap-3 border-b border-[rgba(65,87,61,.15)] py-1"
                >
                  <dt>
                    <Eyebrow className="text-[#41573D] opacity-70">
                      {key}
                    </Eyebrow>
                  </dt>
                  <dd className="font-mono text-[12px] text-[#41573D]">
                    {count}
                  </dd>
                </div>
              ))}
            </dl>
          )}
          <Button
            type="button"
            variant="secondary"
            className="mt-4.5"
            onClick={() => router.push('/admin')}
          >
            Back to overview
          </Button>
        </Card>
      )}

      {isLoading && !deletionResult && (
        <Card className="p-8 text-center text-[13px] text-[var(--fg-subtle)]">
          Loading workspace…
        </Card>
      )}

      {error && !isLoading && (
        <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
          {error}
        </p>
      )}

      {enterprise && !deletionResult && (
        <div className="flex flex-col gap-4.5">
          <EnterpriseDetailPanel enterprise={enterprise} />

          <Card className="border-[rgba(176,92,69,.3)] p-5">
            <h3 className="text-[15px] font-semibold text-[var(--clay-deep)]">
              Danger zone
            </h3>
            <p className="mt-1.5 mb-3.5 text-[12.5px] leading-[1.6] text-[var(--fg-muted)]">
              Deleting removes this workspace and everything scoped to it —
              people, conversations, messages, documents, embeddings, tokens
              and settings. Signup codes are kept for the audit trail.
            </p>
            <Button
              type="button"
              variant="danger"
              onClick={() => setDeleteOpen(true)}
            >
              Delete workspace
            </Button>
          </Card>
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
