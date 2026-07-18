import { WaitlistForm } from '@/components/forms/WaitlistForm';

export function WaitlistCTA() {
  return (
    <section id="waitlist" className="scroll-mt-20 px-6 py-24">
      <div className="relative mx-auto max-w-3xl text-center">
        {/* Subtle background glow */}
        <div className="pointer-events-none absolute inset-0 -z-10 mx-auto h-full w-full rounded-full bg-[#5f66f8]/5 blur-[80px]" />

        <h2 className="mb-4 text-3xl font-bold text-foreground md:text-4xl">
          Be the First to Try <span className="text-primary">Flowabot</span>
        </h2>
        <p className="mx-auto mb-10 max-w-xl text-foreground-muted">
          Join the waitlist to get early access when we launch. We&apos;ll keep
          you updated on our progress.
        </p>
        <div className="flex justify-center">
          <WaitlistForm />
        </div>
      </div>
    </section>
  );
}
