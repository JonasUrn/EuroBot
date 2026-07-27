'use client';

import { Button } from '@/components/ui';

interface EmptyChatProps {
  onNewChat: () => void;
}

const POINTS = [
  {
    title: 'Straight answers',
    body: 'The assistant reads the company’s own documents.',
  },
  {
    title: 'Always awake',
    body: 'Ask at any hour and get a reply right away.',
  },
  {
    title: 'A person when needed',
    body: 'Anything it cannot answer goes to a human.',
  },
];

export function EmptyChat({ onNewChat }: EmptyChatProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center px-6 py-10">
      <div className="grid h-16 w-16 place-items-center rounded-2xl bg-[var(--indigo-tint)] text-[var(--indigo)]">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          className="h-7 w-7"
        >
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      </div>

      <h2 className="mt-5 text-[24px] font-semibold tracking-[-0.02em]">
        Welcome to EuroBot
      </h2>
      <p className="mt-2 max-w-sm text-center text-[13.5px] leading-[1.6] text-[var(--fg-muted)] text-pretty">
        Ask a company a question and get an answer in seconds.
      </p>

      <Button size="lg" className="mt-6" onClick={onNewChat}>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          className="h-[15px] w-[15px]"
        >
          <path d="M12 5v14M5 12h14" />
        </svg>
        Ask something new
      </Button>

      <div className="mt-10 grid w-full max-w-xl gap-3 sm:grid-cols-3">
        {POINTS.map((point) => (
          <div
            key={point.title}
            className="rounded-2xl border border-[var(--border)] bg-[var(--bg-raised)] p-4"
          >
            <h3 className="text-[13px] font-semibold">{point.title}</h3>
            <p className="mt-1.5 text-[12px] leading-[1.55] text-[var(--fg-muted)]">
              {point.body}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
