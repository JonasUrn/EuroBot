'use client';

import { Card, Badge } from '@/components/ui';
import type { UsageSummary } from '@/api';

export function money(value: number) {
  return `$${value.toFixed(4)}`;
}

export function megabytes(value: number) {
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function Meter({
  label,
  reading,
  pct,
  danger,
}: {
  label: string;
  reading: string;
  pct: number;
  danger?: boolean;
}) {
  return (
    <div>
      <div className="mb-[7px] flex items-baseline justify-between gap-3">
        <span className="text-[12.5px] font-medium">{label}</span>
        <span className="font-mono text-[11.5px] text-[var(--fg-subtle)]">
          {reading}
        </span>
      </div>
      <div className="h-[7px] overflow-hidden rounded-full bg-[var(--grey)]">
        <div
          className="h-full rounded-full"
          style={{
            width: `${Math.min(100, Math.max(0, pct))}%`,
            background: danger ? 'var(--clay-deep)' : 'var(--indigo)',
          }}
        />
      </div>
    </div>
  );
}

/**
 * The three usage bars on their own — the Overview and Settings screens both
 * render these inside their own card chrome.
 */
export function UsageMeters({ usage }: { usage: UsageSummary }) {
  const storageLimit = usage.storage_limit_bytes ?? 0;

  return (
    <div className="flex flex-col gap-4">
      {usage.plan_type === 'trial' && (
        <>
          <Meter
            label="Replies"
            reading={`${money(usage.usage_reply_cost)} / ${money(usage.reply_limit)}`}
            pct={(usage.usage_reply_cost / usage.reply_limit) * 100}
            danger={usage.is_reply_limit_reached}
          />
          <Meter
            label="Reading documents"
            reading={`${money(usage.usage_embedding_cost)} / ${money(usage.embedding_limit)}`}
            pct={(usage.usage_embedding_cost / usage.embedding_limit) * 100}
            danger={usage.is_embedding_limit_reached}
          />
        </>
      )}
      {storageLimit > 0 ? (
        <Meter
          label="Storage"
          reading={`${megabytes(usage.storage_used_bytes)} / ${megabytes(storageLimit)}`}
          pct={(usage.storage_used_bytes / storageLimit) * 100}
          danger={usage.is_storage_limit_reached}
        />
      ) : (
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-[12.5px] font-medium">Storage</span>
          <span className="font-mono text-[11.5px] text-[var(--fg-subtle)]">
            {megabytes(usage.storage_used_bytes)} used
          </span>
        </div>
      )}
    </div>
  );
}

export function UsageDashboard({ usage }: { usage: UsageSummary }) {
  const anyLimitReached =
    usage.is_embedding_limit_reached ||
    usage.is_reply_limit_reached ||
    usage.is_storage_limit_reached;

  return (
    <Card className="px-5 pt-5 pb-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[15px] font-semibold">
          {usage.plan_type === 'trial' ? 'Trial plan' : 'Your own key'}
        </h2>
        <Badge variant={usage.plan_type === 'trial' ? 'indigo' : 'sage'}>
          {usage.plan_type === 'trial' ? 'Demo' : 'Own key'}
        </Badge>
      </div>
      <p className="mt-1.5 mb-4.5 text-[12.5px] text-[var(--fg-subtle)]">
        Estimated usage, refreshed hourly.
      </p>

      <UsageMeters usage={usage} />

      {usage.plan_type === 'byok' && (
        <div className="mt-4.5 flex gap-2.5 rounded-xl bg-[var(--indigo-tint)] px-3.5 py-3">
          <p className="text-[12.5px] leading-[1.55] text-[var(--indigo-deep)]">
            Estimated API costs so far: {money(usage.total_cost)}. Your key is
            stored encrypted and used only for this workspace — set a spending
            cap in your OpenAI account.
          </p>
        </div>
      )}

      {anyLimitReached && (
        <div className="mt-4.5 flex gap-2.5 rounded-xl bg-[var(--amber)] px-3.5 py-3">
          <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-[var(--amber-dot)] text-[10px] font-bold text-white">
            !
          </span>
          <p className="text-[12.5px] leading-[1.55] text-[#7A5518]">
            A limit has been reached. Email{' '}
            <a href={`mailto:${usage.contact_email}`} className="font-semibold">
              {usage.contact_email}
            </a>{' '}
            to keep going.
          </p>
        </div>
      )}
    </Card>
  );
}
