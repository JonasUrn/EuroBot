import type { ReactNode } from 'react';

interface AuthShellProps {
  eyebrow?: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  sideContent?: ReactNode;
  wide?: boolean;
}

export function AuthShell({
  eyebrow,
  title,
  subtitle,
  children,
  sideContent,
  wide = false,
}: AuthShellProps) {
  const hasSideContent = Boolean(sideContent);

  return (
    <main className="min-h-screen bg-[#f4f5ff] px-4 py-10 text-[#111827]">
      <div
        className={`mx-auto grid min-h-[calc(100vh-5rem)] items-center gap-6 ${
          wide
            ? hasSideContent
              ? 'max-w-5xl lg:grid-cols-[0.9fr_1.1fr]'
              : 'max-w-3xl'
            : 'max-w-md'
        }`}
      >
        {sideContent}
        <section className="w-full rounded-lg border border-[#dbe3f4] bg-white p-8 shadow-sm">
          <div className="mb-8 text-center">
            <p className="text-3xl font-semibold text-[#5864f2]">Flowabot</p>
            {eyebrow && (
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-[#5864f2]">
                {eyebrow}
              </p>
            )}
            <h1 className="mt-3 text-2xl font-semibold text-[#111827]">
              {title}
            </h1>
            <p className="mt-2 text-sm text-[#64748b]">{subtitle}</p>
          </div>
          {children}
        </section>
      </div>
    </main>
  );
}
