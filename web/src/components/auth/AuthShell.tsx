import type { ReactNode } from 'react';

interface AuthShellProps {
  eyebrow?: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  /** Replaces the default marketing panel on the right. */
  sideContent?: ReactNode;
  /** Widens the form column — for the multi-step company registration. */
  wide?: boolean;
}

function MarketingPanel() {
  return (
    <div className="flex flex-1 flex-col justify-between overflow-hidden rounded-[22px] border border-[var(--border-soft)] bg-[var(--bg-header)] p-9">
      <p className="font-mono text-[10px] tracking-[0.14em] text-[var(--fg-faint)] uppercase">
        Customer support, quieter
      </p>
      <div>
        <p className="max-w-[26ch] text-[24px] leading-[1.45] font-medium tracking-[-0.015em] text-pretty">
          Your bot answers the easy nine out of ten. You keep the tenth.
        </p>
      </div>
      <p className="text-[12.5px] text-[var(--fg-subtle)]">
        One inbox for everything the bot could not finish on its own.
      </p>
    </div>
  );
}

export function AuthShell({
  eyebrow,
  title,
  subtitle,
  children,
  sideContent,
  wide = false,
}: AuthShellProps) {
  return (
    <main className="flex min-h-[100dvh] bg-[var(--bg)] text-[var(--fg)]">
      <div className="flex min-w-0 flex-1 items-center justify-center overflow-y-auto px-5 py-10 md:px-10">
        <div className={`w-full ${wide ? 'max-w-[560px]' : 'max-w-[392px]'}`}>
          <div className="flex items-center gap-2.5">
            <div className="grid h-[30px] w-[30px] place-items-center rounded-[10px] bg-[var(--fg)] text-[12.5px] font-bold text-[var(--fg-inverse)]">
              E
            </div>
            <span className="text-[15px] font-semibold tracking-[-0.01em]">
              EuroBot
            </span>
          </div>

          {eyebrow && (
            <p className="mt-7 font-mono text-[10px] tracking-[0.14em] text-[var(--fg-faint)] uppercase">
              {eyebrow}
            </p>
          )}
          <h1
            className={`text-[26px] font-semibold tracking-[-0.02em] ${eyebrow ? 'mt-2' : 'mt-7'}`}
          >
            {title}
          </h1>
          <p className="mt-2 text-[14px] leading-[1.55] text-[var(--fg-muted)]">
            {subtitle}
          </p>

          <div className="mt-6">{children}</div>
        </div>
      </div>

      <div className="hidden w-[44%] max-w-[620px] shrink-0 py-5 pr-5 lg:flex">
        {sideContent ?? <MarketingPanel />}
      </div>
    </main>
  );
}
