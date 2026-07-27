'use client';

import { cn } from '@/lib/cn';
import type { PlanType } from '@/types';

interface PlanSelectorProps {
  selectedPlan: PlanType;
  onChange: (plan: PlanType) => void;
}

const PLANS: {
  value: PlanType;
  eyebrow: string;
  title: string;
  body: string;
}[] = [
  {
    value: 'trial',
    eyebrow: 'Trial',
    title: 'We cover the first $7',
    body: '40 MB of documents, $3 of reading and $4 of replies on us. Enough to see whether it works for you.',
  },
  {
    value: 'byok',
    eyebrow: 'Your own key',
    title: 'Use your OpenAI key',
    body: 'The same 40 MB of documents, with replies billed to your own OpenAI account so nothing runs out.',
  },
];

export function PlanSelector({ selectedPlan, onChange }: PlanSelectorProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {PLANS.map((plan) => (
        <button
          key={plan.value}
          type="button"
          onClick={() => onChange(plan.value)}
          className={cn(
            'cursor-pointer rounded-2xl border p-4 text-left transition-colors',
            selectedPlan === plan.value
              ? 'border-[var(--indigo)] bg-[var(--indigo-tint)]'
              : 'border-[var(--border-strong)] bg-[var(--bg-raised)] hover:bg-[var(--bg-sunken)]'
          )}
        >
          <p className="font-mono text-[10px] tracking-[0.12em] text-[var(--fg-faint)] uppercase">
            {plan.eyebrow}
          </p>
          <h3 className="mt-2 text-[15px] font-semibold tracking-[-0.01em]">
            {plan.title}
          </h3>
          <p className="mt-2 text-[12.5px] leading-[1.55] text-[var(--fg-muted)]">
            {plan.body}
          </p>
        </button>
      ))}
    </div>
  );
}
