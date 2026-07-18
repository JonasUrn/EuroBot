'use client';

export function ThinkingIndicator() {
  return (
    <div className="flex items-center gap-2">
      <div className="flex items-center gap-1">
        <span className="w-1.5 h-1.5 rounded-full bg-foreground-muted animate-bounce-dot dot-1" />
        <span className="w-1.5 h-1.5 rounded-full bg-foreground-muted animate-bounce-dot dot-2" />
        <span className="w-1.5 h-1.5 rounded-full bg-foreground-muted animate-bounce-dot dot-3" />
      </div>
      <span className="text-xs text-foreground-muted">thinking</span>
    </div>
  );
}
