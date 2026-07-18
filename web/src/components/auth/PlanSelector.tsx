'use client';

import type { PlanType } from '@/types';

interface PlanSelectorProps {
  selectedPlan: PlanType;
  onChange: (plan: PlanType) => void;
}

export function PlanSelector({ selectedPlan, onChange }: PlanSelectorProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <button
        type="button"
        onClick={() => onChange('trial')}
        className={`rounded-lg border p-4 text-left transition-colors ${
          selectedPlan === 'trial'
            ? 'border-[#5864f2] bg-[#eef1ff]'
            : 'border-[#dbe3f4] bg-white hover:border-[#94a3b8]'
        }`}
      >
        <p className="text-sm font-semibold text-[#5864f2]">Trial</p>
        <h3 className="mt-1 text-lg font-semibold text-[#111827]">
          $7 demo credit + 40MB storage
        </h3>
        <p className="mt-2 text-sm text-[#475569]">
          Includes 40MB storage with demo chatbot credits ($3 embedding and $4
          replies).
        </p>
      </button>

      <button
        type="button"
        onClick={() => onChange('byok')}
        className={`rounded-lg border p-4 text-left transition-colors ${
          selectedPlan === 'byok'
            ? 'border-[#5864f2] bg-[#eef1ff]'
            : 'border-[#dbe3f4] bg-white hover:border-[#94a3b8]'
        }`}
      >
        <p className="text-sm font-semibold text-[#5864f2]">Bring your key</p>
        <h3 className="mt-1 text-lg font-semibold text-[#111827]">
          40MB storage + BYOK
        </h3>
        <p className="mt-2 text-sm text-[#475569]">
          Includes the same 40MB storage, and your own OpenAI key prevents
          exhausting demo chatbot limits.
        </p>
      </button>
    </div>
  );
}
