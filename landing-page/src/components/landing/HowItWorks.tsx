const steps = [
  {
    title: 'Upload your help docs',
    description:
      'Add the PDFs, Word files and text you already use to answer customers.',
  },
  {
    title: 'Invite your team',
    description:
      'Add your agents and decide whether the bot can hand conversations off to them.',
  },
  {
    title: 'Paste the snippet and go live',
    description:
      'The widget starts answering on your site. Your team picks up whatever lands in the inbox.',
  },
];

export function HowItWorks() {
  return (
    <section
      id="how-it-works"
      className="border-y border-[var(--border)] bg-[var(--bg-header)] px-4 py-20 sm:px-6 md:py-24"
    >
      <div className="mx-auto max-w-6xl">
        <h2 className="text-[30px] leading-[1.15] font-semibold tracking-[-0.02em] sm:text-[36px]">
          Set up in an afternoon
        </h2>
        <ol className="mt-12 grid gap-10 md:grid-cols-3 md:gap-8">
          {steps.map((step, index) => (
            <li key={step.title} className="border-t border-[var(--fg)] pt-5">
              <span className="font-mono text-[13px] text-[var(--fg-subtle)]">
                Step {index + 1}
              </span>
              <h3 className="mt-2 text-[17px] font-semibold">{step.title}</h3>
              <p className="mt-2 max-w-[38ch] text-[13.5px] leading-[1.65] text-[var(--fg-muted)]">
                {step.description}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
