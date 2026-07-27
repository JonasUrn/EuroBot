'use client';

export function ThinkingIndicator() {
  return (
    <div className="flex items-center gap-1">
      <span className="animate-eb-dot dot-1 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
      <span className="animate-eb-dot dot-2 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
      <span className="animate-eb-dot dot-3 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
    </div>
  );
}
