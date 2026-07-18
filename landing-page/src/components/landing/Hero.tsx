import { WaitlistForm } from '@/components/forms/WaitlistForm';

export function Hero() {
  return (
    <section className="relative flex min-h-screen items-center justify-center overflow-hidden px-6 pt-32 pb-20">
      {/* Decorative gradient blurs */}
      <div className="pointer-events-none absolute top-20 right-[-10%] h-[500px] w-[500px] rounded-full bg-[#5f66f8]/20 blur-[120px]" />
      <div className="pointer-events-none absolute bottom-10 left-[-10%] h-[400px] w-[400px] rounded-full bg-[#5864f2]/15 blur-[100px]" />

      <div className="relative z-10 mx-auto flex max-w-3xl flex-col items-center text-center">
        {/* Coming Soon badge */}
        <div className="animate-fade-in-up mb-6 inline-flex items-center rounded-full border border-primary/20 bg-primary/10 px-4 py-1.5 text-sm font-medium text-primary-light">
          <svg
            className="mr-2 h-4 w-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 6v6l4 2"
            />
            <circle cx="12" cy="12" r="10" />
          </svg>
          Coming Soon
        </div>

        {/* Headline */}
        <h1 className="animate-fade-in-up mb-6 text-4xl font-bold leading-tight tracking-tight text-foreground md:text-5xl lg:text-6xl">
          Customer Support{' '}
          <span className="bg-gradient-to-r from-[#5f66f8] to-[#818cf8] bg-clip-text text-transparent">
            That Learns
          </span>{' '}
          and Grows With You
        </h1>

        {/* Subheadline */}
        <p className="animate-fade-in-up-delay mb-10 max-w-2xl text-lg text-foreground-muted md:text-xl">
          Flowabot automates customer support with AI trained on your knowledge
          base. When AI can&apos;t answer, it seamlessly hands off to your team
          — and learns from every interaction.
        </p>

        {/* Waitlist form */}
        <div className="animate-fade-in-up-delay-2 flex w-full justify-center">
          <WaitlistForm />
        </div>
      </div>
    </section>
  );
}
