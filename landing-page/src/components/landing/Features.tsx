const features = [
  {
    title: 'Answers from your own docs',
    description:
      'Upload PDF, Word or plain-text files. The assistant answers from them, not from the open internet.',
  },
  {
    title: 'A person when it matters',
    description:
      'Turn on handoff and conversations the bot can’t finish go to your team’s shared inbox. Leave it off to run AI-only.',
  },
  {
    title: 'Learns from your team',
    description:
      'When an agent answers something the bot missed, that answer can be reused in future conversations.',
  },
  {
    title: 'One snippet to embed',
    description:
      'List the websites allowed to use the chat, then paste one snippet to add the widget.',
  },
  {
    title: 'Several companies, one login',
    description:
      'Run support for more than one business from the same account, each with its own docs and team.',
  },
  {
    title: 'See what customers ask',
    description:
      'Browse past conversations and usage to find the gaps in your docs.',
  },
];

export function Features() {
  return (
    <section id="features" className="px-4 py-20 sm:px-6 md:py-28">
      <div className="mx-auto max-w-6xl">
        <h2 className="max-w-[22ch] text-[30px] leading-[1.15] font-semibold tracking-[-0.02em] sm:text-[36px]">
          A support desk that does the repetitive part for you
        </h2>
        <dl className="mt-12 grid gap-px overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--border)] shadow-[var(--shadow-card)] sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature) => (
            <div
              key={feature.title}
              className="bg-[var(--bg-raised)] p-6 lg:p-7"
            >
              <dt className="text-[15px] font-semibold">{feature.title}</dt>
              <dd className="mt-2 text-[13.5px] leading-[1.65] text-[var(--fg-muted)]">
                {feature.description}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
