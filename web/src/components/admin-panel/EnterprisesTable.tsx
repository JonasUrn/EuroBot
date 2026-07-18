'use client';

import Link from 'next/link';
import type { EnterpriseSummary } from '@/types';

interface EnterprisesTableProps {
  enterprises: EnterpriseSummary[];
  isLoading: boolean;
}

function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`;
}

function formatCost(value: number): string {
  return `$${value.toFixed(4)}`;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString();
  } catch {
    return iso;
  }
}

export function EnterprisesTable({
  enterprises,
  isLoading,
}: EnterprisesTableProps) {
  if (isLoading) {
    return (
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
        Loading enterprises...
      </div>
    );
  }

  if (enterprises.length === 0) {
    return (
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
        No enterprises on the platform yet.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-900">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-800 text-sm">
          <thead className="bg-slate-900/80 text-xs uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Company</th>
              <th className="px-4 py-3 text-left font-medium">Plan</th>
              <th className="px-4 py-3 text-left font-medium">Key</th>
              <th className="px-4 py-3 text-right font-medium">Users</th>
              <th className="px-4 py-3 text-right font-medium">Convs</th>
              <th className="px-4 py-3 text-right font-medium">Docs</th>
              <th className="px-4 py-3 text-right font-medium">Storage</th>
              <th className="px-4 py-3 text-right font-medium">Embed $</th>
              <th className="px-4 py-3 text-right font-medium">Reply $</th>
              <th className="px-4 py-3 text-left font-medium">Created</th>
              <th className="px-4 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {enterprises.map((ent) => (
              <tr key={ent.id} className="hover:bg-slate-800/40">
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-100">{ent.name}</div>
                  <div className="text-xs text-slate-500">
                    {ent.owner_email ?? ent.email}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <span className="inline-flex rounded-full bg-slate-800 px-2 py-0.5 text-xs uppercase tracking-wide text-slate-300">
                    {ent.plan_type}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {ent.has_openai_key ? (
                    <span className="text-emerald-400">●</span>
                  ) : (
                    <span className="text-slate-600">○</span>
                  )}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {ent.user_count}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {ent.conversation_count}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {ent.document_count}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {formatBytes(ent.storage_used_bytes)}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {formatCost(ent.usage_embedding_cost)}
                </td>
                <td className="px-4 py-3 text-right text-slate-300">
                  {formatCost(ent.usage_reply_cost)}
                </td>
                <td className="px-4 py-3 text-slate-400">
                  {formatDate(ent.created_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    href={`/admin/enterprises/${ent.id}`}
                    className="text-xs font-medium text-indigo-400 hover:text-indigo-300"
                  >
                    Details →
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
