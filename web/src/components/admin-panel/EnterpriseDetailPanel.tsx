'use client';

import type { EnterpriseDetail } from '@/types';

interface EnterpriseDetailPanelProps {
  enterprise: EnterpriseDetail;
}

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

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

interface StatProps {
  label: string;
  value: string;
  hint?: string;
}

function Stat({ label, value, hint }: StatProps) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="text-xs uppercase tracking-wider text-slate-500">
        {label}
      </div>
      <div className="mt-1 text-lg font-semibold text-slate-100">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

export function EnterpriseDetailPanel({
  enterprise,
}: EnterpriseDetailPanelProps) {
  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-xl font-semibold text-slate-100">
              {enterprise.name}
            </h3>
            <p className="mt-1 text-sm text-slate-400">
              Owner:{' '}
              <span className="text-slate-300">
                {enterprise.owner_email ?? enterprise.email}
              </span>
            </p>
            <p className="text-sm text-slate-400">
              Contact:{' '}
              <span className="text-slate-300">{enterprise.email}</span>
            </p>
          </div>
          <div className="flex flex-col items-end gap-1 text-sm">
            <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs uppercase tracking-wide text-slate-300">
              {enterprise.plan_type}
            </span>
            <span className="text-xs text-slate-500">
              OpenAI key:{' '}
              {enterprise.has_openai_key ? (
                <span className="text-emerald-400">present</span>
              ) : (
                <span className="text-slate-500">absent</span>
              )}
            </span>
          </div>
        </div>
        <div className="mt-4 grid gap-4 text-sm text-slate-400 sm:grid-cols-2">
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-500">
              Enterprise ID
            </div>
            <div className="mt-0.5 font-mono text-xs text-slate-300">
              {enterprise.id}
            </div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-500">
              Created
            </div>
            <div className="mt-0.5 text-slate-300">
              {formatDateTime(enterprise.created_at)}
            </div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-500">
              Privacy accepted
            </div>
            <div className="mt-0.5 text-slate-300">
              {formatDateTime(enterprise.privacy_accepted_at)}
              {enterprise.privacy_version && (
                <span className="ml-2 text-xs text-slate-500">
                  v{enterprise.privacy_version}
                </span>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Users" value={enterprise.user_count.toString()} />
        <Stat
          label="Conversations"
          value={enterprise.conversation_count.toString()}
        />
        <Stat
          label="Documents"
          value={enterprise.document_count.toString()}
          hint={`${formatBytes(enterprise.storage_used_bytes)} stored`}
        />
        <Stat
          label="Storage"
          value={formatBytes(enterprise.storage_used_bytes)}
        />
        <Stat
          label="Embedding cost"
          value={`$${enterprise.usage_embedding_cost.toFixed(4)}`}
        />
        <Stat
          label="Reply cost"
          value={`$${enterprise.usage_reply_cost.toFixed(4)}`}
        />
        <Stat
          label="Total usage"
          value={`$${(
            enterprise.usage_embedding_cost + enterprise.usage_reply_cost
          ).toFixed(4)}`}
        />
      </div>
    </div>
  );
}
