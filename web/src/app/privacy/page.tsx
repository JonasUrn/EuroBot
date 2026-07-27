import Link from 'next/link';

export default function PrivacyPage() {
  return (
    <main className="min-h-[100dvh] bg-[var(--bg)] px-5 py-10 text-[var(--fg)]">
      <article className="mx-auto max-w-3xl rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] p-8 shadow-[var(--shadow-card)]">
        <p className="font-mono text-[10px] tracking-[0.14em] text-[var(--fg-faint)] uppercase">
          EuroBot demo
        </p>
        <h1 className="mt-3 text-[28px] font-semibold tracking-[-0.02em]">
          Privacy policy
        </h1>
        <p className="mt-4 text-[13.5px] leading-[1.7] text-[var(--fg-muted)]">
          EuroBot is currently provided as a demo environment for evaluation
          purposes. It is not intended for production use, regulated workloads,
          sensitive personal information, financial records, medical data, or
          confidential business material.
        </p>

        <section className="mt-7 space-y-3.5 text-[13.5px] leading-[1.7] text-[var(--fg-muted)]">
          <h2 className="text-[17px] font-semibold text-[var(--fg)]">
            Demo disclaimer
          </h2>
          <p>
            You are responsible for the information you enter, upload, or share
            through this demo. EuroBot does not guarantee availability,
            accuracy, security outcomes, data retention, cost control, or
            uninterrupted service. We do not accept responsibility for mishaps,
            losses, damages, business impact, provider charges, or decisions
            made based on demo output.
          </p>
          <p>
            Uploaded documents, conversations, account data, and configuration
            may be processed to provide support responses, test product
            behavior, and operate the demo. Data may be deleted as part of demo
            maintenance.
          </p>
        </section>

        <section className="mt-7 space-y-3.5 text-[13.5px] leading-[1.7] text-[var(--fg-muted)]">
          <h2 className="text-[17px] font-semibold text-[var(--fg)]">
            API keys
          </h2>
          <p>
            If you choose the bring-your-own-key plan, your OpenAI API key is
            encrypted before submission, encrypted at rest, and used only for
            your organization. The key is never returned by the API after it is
            saved.
          </p>
          <p>
            Use a separate OpenAI key for this demo and set a spending cap in
            OpenAI before submitting the key. You remain responsible for any API
            usage or provider charges connected to your key.
          </p>
        </section>

        <section className="mt-7 space-y-3.5 text-[13.5px] leading-[1.7] text-[var(--fg-muted)]">
          <h2 className="text-[17px] font-semibold text-[var(--fg)]">
            Contact
          </h2>
          <p>
            For questions, feedback, or access beyond the demo capacity, email{' '}
            <a href="mailto:hello@eurobot.io" className="font-semibold">
              hello@eurobot.io
            </a>
            .
          </p>
        </section>

        <Link
          href="/"
          className="mt-8 inline-flex rounded-xl bg-[var(--fg)] px-4 py-2.5 text-[13px] font-semibold text-[var(--fg-inverse)] transition-colors hover:bg-[#33302B] hover:text-[var(--fg-inverse)] hover:no-underline"
        >
          Back to sign in
        </Link>
      </article>
    </main>
  );
}
