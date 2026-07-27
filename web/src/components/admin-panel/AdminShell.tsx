'use client';

import type { ReactNode } from 'react';
import { useAdminAuth } from '@/context/AdminAuthContext';
import { Badge, Button } from '@/components/ui';

interface AdminShellProps {
  children: ReactNode;
  title: string;
  subtitle?: string;
}

export function AdminShell({ children, title, subtitle }: AdminShellProps) {
  const { admin, logout } = useAdminAuth();

  return (
    <main className="flex min-h-[100dvh] flex-col bg-[var(--bg)] text-[var(--fg)]">
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-5 border-b border-[var(--border)] px-6 pt-5.5 pb-4.5 md:px-7">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-[20px] font-semibold tracking-[-0.015em]">
              EuroBot control
            </h1>
            <Badge variant="dark" mono>
              Internal
            </Badge>
          </div>
          <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
            {subtitle ?? title}
          </p>
        </div>
        <div className="flex items-center gap-3.5">
          {admin && (
            <span className="font-mono text-[11.5px] text-[var(--fg-faint)]">
              {admin.email}
            </span>
          )}
          <Button type="button" variant="secondary" size="sm" onClick={logout}>
            Sign out
          </Button>
        </div>
      </header>

      <section className="min-h-0 flex-1 overflow-y-auto px-6 pt-5.5 pb-10 md:px-7">
        {children}
      </section>
    </main>
  );
}
