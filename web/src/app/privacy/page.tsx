import Link from 'next/link';

export default function PrivacyPage() {
  return (
    <main className="min-h-screen bg-[#eef1f7] px-4 py-10 text-[#111827]">
      <article className="mx-auto max-w-3xl rounded-lg border border-[#dbe3f4] bg-white p-7 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-[#2563eb]">
          Flowabot demo
        </p>
        <h1 className="mt-3 text-3xl font-semibold">Privacy policy</h1>
        <p className="mt-4 text-sm leading-6 text-[#475569]">
          Flowabot is currently provided as a demo environment for evaluation
          purposes. It is not intended for production use, regulated workloads,
          sensitive personal information, financial records, medical data, or
          confidential business material.
        </p>

        <section className="mt-7 space-y-4 text-sm leading-6 text-[#475569]">
          <h2 className="text-xl font-semibold text-[#111827]">
            Demo disclaimer
          </h2>
          <p>
            You are responsible for the information you enter, upload, or share
            through this demo. Flowabot does not guarantee availability,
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

        <section className="mt-7 space-y-4 text-sm leading-6 text-[#475569]">
          <h2 className="text-xl font-semibold text-[#111827]">API keys</h2>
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

        <section className="mt-7 space-y-4 text-sm leading-6 text-[#475569]">
          <h2 className="text-xl font-semibold text-[#111827]">Contact</h2>
          <p>
            For questions, feedback, or access beyond the demo capacity, contact
            support@flowabot.com.
          </p>
        </section>

        <Link
          href="/"
          className="mt-8 inline-flex rounded-lg bg-[#1f2937] px-4 py-2 text-sm font-semibold text-white"
        >
          Back to sign in
        </Link>
      </article>
    </main>
  );
}
