import { WaitlistForm } from '@/components/forms/WaitlistForm';

export function WaitlistCTA() {
  return (
    <section id="waitlist" className="scroll-mt-20 px-4 pb-24 sm:px-6">
      <div className="mx-auto max-w-6xl rounded-[22px] border border-[var(--border-soft)] bg-[var(--bg-header)] px-6 py-12 sm:px-12 sm:py-16">
        <h2 className="max-w-[20ch] text-[30px] leading-[1.15] font-semibold tracking-[-0.02em] sm:text-[36px]">
          Get early access to EuroBot
        </h2>
        <p className="mt-4 max-w-[52ch] text-[15px] leading-[1.65] text-[var(--fg-muted)]">
          We’re letting small support teams in a few at a time. Leave your email
          and we’ll write when there’s a place for you.
        </p>
        <div className="mt-8">
          <WaitlistForm />
        </div>
      </div>
    </section>
  );
}
