'use client';

import { Badge, Card, Eyebrow } from '@/components/ui';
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

function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <Card className="px-4.5 pt-4 pb-3.5">
      <Eyebrow>{label}</Eyebrow>
      <p className="mt-2 font-mono text-[22px] leading-none font-medium tracking-[-0.02em]">
        {value}
      </p>
      {hint && (
        <p className="mt-2 text-[11.5px] text-[var(--fg-faint)]">{hint}</p>
      )}
    </Card>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <Eyebrow>{label}</Eyebrow>
      <div className="mt-1 text-[13px] text-[var(--fg-strong)]">{children}</div>
    </div>
  );
}

export function EnterpriseDetailPanel({
  enterprise,
}: EnterpriseDetailPanelProps) {
  return (
    <div className="flex flex-col gap-4.5">
      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h3 className="text-[19px] font-semibold tracking-[-0.015em]">
              {enterprise.name}
            </h3>
            <p className="mt-1.5 font-mono text-[11.5px] text-[var(--fg-faint)]">
              {enterprise.owner_email ?? enterprise.email}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Badge variant={enterprise.plan_type === 'trial' ? 'amber' : 'indigo'}>
              {enterprise.plan_type === 'trial' ? 'Trial' : 'Own key'}
            </Badge>
            <Badge variant={enterprise.has_openai_key ? 'sage' : 'neutral'}>
              {enterprise.has_openai_key ? 'Key present' : 'No key'}
            </Badge>
          </div>
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <Field label="Workspace ID">
            <span className="font-mono text-[12px] break-all">
              {enterprise.id}
            </span>
          </Field>
          <Field label="Contact">{enterprise.email}</Field>
          <Field label="Created">{formatDateTime(enterprise.created_at)}</Field>
          <Field label="Privacy accepted">
            {formatDateTime(enterprise.privacy_accepted_at)}
            {enterprise.privacy_version && (
              <span className="ml-2 font-mono text-[11px] text-[var(--fg-faint)]">
                v{enterprise.privacy_version}
              </span>
            )}
          </Field>
        </div>
      </Card>

      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="People" value={enterprise.user_count.toString()} />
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
          label="Total usage"
          value={`$${(
            enterprise.usage_embedding_cost + enterprise.usage_reply_cost
          ).toFixed(4)}`}
          hint={`$${enterprise.usage_reply_cost.toFixed(4)} replies · $${enterprise.usage_embedding_cost.toFixed(4)} reading`}
        />
      </div>
    </div>
  );
}
