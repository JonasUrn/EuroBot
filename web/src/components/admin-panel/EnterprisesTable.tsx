'use client';

import Link from 'next/link';
import { Badge, Card, CardHeader } from '@/components/ui';
import type { EnterpriseSummary } from '@/types';

interface EnterprisesTableProps {
  enterprises: EnterpriseSummary[];
  isLoading: boolean;
}

const COLUMNS =
  'grid-cols-[minmax(0,1.4fr)_minmax(0,1.6fr)_110px_90px_90px_90px_130px_80px]';

function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`;
}

function formatDate(iso: string): string {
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

export function EnterprisesTable({
  enterprises,
  isLoading,
}: EnterprisesTableProps) {
  return (
    <Card>
      <CardHeader
        title="Workspaces"
        subtitle={
          isLoading
            ? 'Loading…'
            : `${enterprises.length} ${enterprises.length === 1 ? 'workspace' : 'workspaces'} on the platform`
        }
      />

      {isLoading ? (
        <p className="p-8 text-center text-[13px] text-[var(--fg-subtle)]">
          Loading workspaces…
        </p>
      ) : enterprises.length === 0 ? (
        <p className="p-8 text-center text-[13px] text-[var(--fg-subtle)]">
          No workspaces yet.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <div className="min-w-[900px]">
            <div
              className={`grid ${COLUMNS} gap-3.5 border-b border-[var(--border-soft)] bg-[var(--bg-sunken)] px-5 py-3`}
            >
              <HeadCell>Company</HeadCell>
              <HeadCell>Workspace ID</HeadCell>
              <HeadCell>Plan</HeadCell>
              <HeadCell align="right">People</HeadCell>
              <HeadCell align="right">Docs</HeadCell>
              <HeadCell align="right">Storage</HeadCell>
              <HeadCell align="right">Created</HeadCell>
              <HeadCell align="right">&nbsp;</HeadCell>
            </div>

            {enterprises.map((ent) => (
              <div
                key={ent.id}
                className={`grid ${COLUMNS} items-center gap-3.5 border-b border-[var(--border-soft)] px-5 py-3.5 transition-colors last:border-b-0 hover:bg-[var(--bg-sunken)]`}
              >
                <div className="min-w-0">
                  <p className="truncate text-[13.5px] font-semibold">
                    {ent.name}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-[10.5px] text-[var(--fg-faint)]">
                    {ent.owner_email ?? ent.email}
                  </p>
                </div>
                <span className="truncate font-mono text-[11.5px] text-[var(--fg-subtle)]">
                  {ent.id}
                </span>
                <span>
                  <Badge
                    variant={ent.plan_type === 'trial' ? 'amber' : 'indigo'}
                  >
                    {ent.plan_type === 'trial' ? 'Trial' : 'Own key'}
                  </Badge>
                </span>
                <span className="text-right font-mono text-[12px]">
                  {ent.user_count}
                </span>
                <span className="text-right font-mono text-[12px]">
                  {ent.document_count}
                </span>
                <span className="text-right font-mono text-[12px] text-[var(--fg-muted)]">
                  {formatBytes(ent.storage_used_bytes)}
                </span>
                <span className="text-right text-[12px] text-[var(--fg-subtle)]">
                  {formatDate(ent.created_at)}
                </span>
                <span className="text-right">
                  <Link
                    href={`/admin/enterprises/${ent.id}`}
                    className="text-[12px] font-semibold"
                  >
                    Details
                  </Link>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
