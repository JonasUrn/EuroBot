'use client';

import type { UsageSummary } from '@/api';

function money(value: number) {
  return `$${value.toFixed(4)}`;
}

function bytes(value: number) {
  return `${(value / (1024 * 1024)).toFixed(1)}MB`;
}

function ProgressRow({
  label,
  value,
  limit,
  danger,
}: {
  label: string;
  value: number;
  limit: number;
  danger?: boolean;
}) {
  const pct = Math.min(100, Math.round((value / limit) * 100));
  return (
    <div>
      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="font-medium text-[#1f2937]">{label}</span>
        <span className="text-[#64748b]">
          {money(value)} / {money(limit)}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-[#e5e7eb]">
        <div
          className={`h-full rounded-full ${danger ? 'bg-[#dc2626]' : 'bg-[#2563eb]'}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function UsageDashboard({ usage }: { usage: UsageSummary }) {
  const storageLimit = usage.storage_limit_bytes ?? 0;
  const storagePct =
    storageLimit > 0
      ? Math.min(
          100,
          Math.round((usage.storage_used_bytes / storageLimit) * 100)
        )
      : 0;

  return (
    <div className="rounded-lg border border-[#dbe3f4] bg-white shadow-sm">
      <div className="border-b border-[#e5e7eb] px-5 py-4">
        <h3 className="text-lg font-semibold text-[#111827]">Demo usage</h3>
        <p className="mt-1 text-sm text-[#64748b]">
          Estimated usage is provided for demo visibility and may not match
          final provider billing.
        </p>
      </div>
      <div className="space-y-5 p-5">
        {usage.plan_type === 'trial' ? (
          <>
            <ProgressRow
              label="Knowledge embedding credit"
              value={usage.usage_embedding_cost}
              limit={usage.embedding_limit}
              danger={usage.is_embedding_limit_reached}
            />
            <ProgressRow
              label="Reply credit"
              value={usage.usage_reply_cost}
              limit={usage.reply_limit}
              danger={usage.is_reply_limit_reached}
            />
            {(usage.is_embedding_limit_reached ||
              usage.is_reply_limit_reached) && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                A demo limit has been reached. Contact {usage.contact_email} to
                continue.
              </div>
            )}
          </>
        ) : (
          <>
            <div>
              <div className="mb-2 flex items-center justify-between text-sm">
                <span className="font-medium text-[#1f2937]">Storage</span>
                <span className="text-[#64748b]">
                  {bytes(usage.storage_used_bytes)} / {bytes(storageLimit)}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-[#e5e7eb]">
                <div
                  className={`h-full rounded-full ${
                    usage.is_storage_limit_reached
                      ? 'bg-[#dc2626]'
                      : 'bg-[#2563eb]'
                  }`}
                  style={{ width: `${storagePct}%` }}
                />
              </div>
            </div>
            <div className="rounded-lg border border-[#dbe3f4] bg-[#f8fafc] px-3 py-2 text-sm text-[#475569]">
              Estimated API costs so far: {money(usage.total_cost)}. Your OpenAI
              key is encrypted and used only for this organization. Set a
              spending cap in OpenAI before using this demo.
            </div>
          </>
        )}
      </div>
    </div>
  );
}
