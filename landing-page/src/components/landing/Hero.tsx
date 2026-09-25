import { WaitlistForm } from '@/components/forms/WaitlistForm';

/**
 * A static picture of the embeddable widget. Every detail in it is something
 * the product does today — the disclosure strip is copied from
 * web/src/widget/WidgetShell.tsx, and the masked line shows the placeholder
 * format produced by api/app/api/pii/masker.py. Names are deliberately not
 * masked in the example: name detection (PII_NER_ENABLED) is off in production.
 * Keep it that way — this preview is a claim.
 */
function WidgetPreview() {
  return (
    <div className="w-full max-w-[400px] overflow-hidden rounded-[22px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-float)]">
      <div className="flex items-center gap-3 border-b border-[var(--border-soft)] px-5 py-4">
        <div className="grid h-8 w-8 place-items-center rounded-[10px] bg-[var(--fg)] text-[12px] font-bold text-[var(--fg-inverse)]">
          E
        </div>
        <div>
          <p className="text-[13.5px] font-semibold">AI Assistant</p>
          <p className="flex items-center gap-1.5 text-[11.5px] text-[var(--fg-subtle)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--sage-dot)]" />
            Answers from Northwind Bikes&apos; help docs
          </p>
        </div>
      </div>

      <div className="flex items-center justify-between gap-3 bg-[var(--indigo-tint)] px-5 py-2 text-[12px] font-medium text-[var(--indigo-deep)]">
        <span>You&apos;re chatting with an AI assistant</span>
        <span className="shrink-0 rounded-lg border border-[var(--indigo)]/25 px-2 py-0.5 text-[11.5px] whitespace-nowrap">
          Talk to a human
        </span>
      </div>

      <div className="space-y-3 bg-[var(--bg-sunken)] px-5 py-5">
        <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-[var(--fg)] px-3.5 py-2.5 text-[13px] leading-[1.5] text-[var(--fg-inverse)]">
          Hi, my frame arrived cracked. You can reach me at ana.k@example.eu or
          +370 612 34567.
        </div>
        <div className="animate-eb-fade eb-delay-1 max-w-[85%] rounded-2xl rounded-bl-md border border-[var(--border)] bg-[var(--bg-raised)] px-3.5 py-2.5 text-[13px] leading-[1.5]">
          Sorry about that. Frames damaged in transit are replaced free within
          30 days. I&apos;ve passed this to the team, and they&apos;ll email you
          at ana.k@example.eu.
        </div>
      </div>

      <div className="animate-eb-fade eb-delay-2 border-t border-dashed border-[var(--border-strong)] px-5 py-4">
        <p className="text-[11.5px] font-semibold text-[var(--fg-muted)]">
          What the AI model received
        </p>
        <p className="mt-1.5 font-mono text-[11.5px] leading-[1.6] text-[var(--fg-subtle)]">
          Hi, my frame arrived cracked. You can reach me at{' '}
          <span className="rounded bg-[var(--amber)] px-1 text-[var(--amber-deep)]">
            {'{Email_1}'}
          </span>{' '}
          or{' '}
          <span className="rounded bg-[var(--amber)] px-1 text-[var(--amber-deep)]">
            {'{Phone_1}'}
          </span>
          .
        </p>
      </div>
    </div>
  );
}

export function Hero() {
  return (
    <section className="px-4 pt-28 pb-20 sm:px-6 md:pt-36 md:pb-28">
      <div className="mx-auto grid max-w-6xl items-center gap-14 lg:grid-cols-[1.1fr_1fr] lg:gap-10">
        <div>
          <p className="inline-flex items-center gap-2 rounded-full border border-[var(--border-strong)] bg-[var(--bg-raised)] px-3 py-1 text-[12px] font-medium text-[var(--fg-muted)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--amber-deep)]" />
            Early access opening soon
          </p>
          <h1 className="mt-6 max-w-[16ch] text-[40px] leading-[1.08] font-semibold tracking-[-0.03em] text-balance sm:text-[52px] lg:text-[60px]">
            Your bot answers the easy nine out of ten. You keep the tenth.
          </h1>
          <p className="mt-6 max-w-[52ch] text-[16px] leading-[1.65] text-[var(--fg-muted)] sm:text-[17px]">
            EuroBot answers customer questions from your own help docs, and
            hands anything it can&apos;t finish to your team&apos;s inbox. It
            runs on servers in Germany.
          </p>
          <div className="mt-9">
            <WaitlistForm />
          </div>
        </div>

        <div className="flex justify-center lg:justify-end">
          <WidgetPreview />
        </div>
      </div>
    </section>
  );
}
