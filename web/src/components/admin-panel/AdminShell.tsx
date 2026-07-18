'use client';

import type { ReactNode } from 'react';
import { useAdminAuth } from '@/context/AdminAuthContext';
import { Button } from '@/components/ui';

interface AdminShellProps {
  children: ReactNode;
  title: string;
  subtitle?: string;
}

export function AdminShell({ children, title, subtitle }: AdminShellProps) {
  const { admin, logout } = useAdminAuth();

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-indigo-400">
              Flowabot Platform
            </p>
            <h1 className="mt-1 text-lg font-semibold">Creator admin</h1>
          </div>
          <div className="flex items-center gap-4">
            {admin && (
              <span className="text-sm text-slate-400">{admin.email}</span>
            )}
            <Button
              type="button"
              variant="secondary"
              onClick={logout}
              className="border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            >
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <section className="mx-auto max-w-7xl px-6 py-10">
        <div className="mb-8">
          <h2 className="text-2xl font-semibold">{title}</h2>
          {subtitle && (
            <p className="mt-1 text-sm text-slate-400">{subtitle}</p>
          )}
        </div>
        {children}
      </section>
    </main>
  );
}
