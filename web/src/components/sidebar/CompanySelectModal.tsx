'use client';

import { useState } from 'react';
import type { OrgSettingsPublic } from '@/api';

interface CompanySelectModalProps {
  companies: OrgSettingsPublic[];
  onSelect: (enterprise_id: string) => void;
  onClose: () => void;
}

export function CompanySelectModal({
  companies,
  onSelect,
  onClose,
}: CompanySelectModalProps) {
  const [search, setSearch] = useState('');

  const filtered = companies.filter((c) =>
    c.title.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-sm rounded-2xl border border-[#e4e7f0] bg-white p-5 shadow-xl">
        <h2 className="mb-4 text-base font-semibold text-[#0f172a]">
          Select a company
        </h2>

        <input
          type="text"
          placeholder="Search companies..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="mb-3 w-full rounded-lg border border-[#e4e7f0] px-3 py-2 text-sm text-[#0f172a] outline-none focus:border-[#334155]"
          autoFocus
        />

        <div className="max-h-60 overflow-y-auto">
          {filtered.length === 0 && (
            <p className="py-4 text-center text-sm text-muted-foreground">
              No companies found
            </p>
          )}
          {filtered.map((company) => (
            <button
              key={company.enterprise_id}
              onClick={() => onSelect(company.enterprise_id)}
              className="w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium text-[#334155] hover:bg-[#f4f6fb]"
            >
              {company.title}
            </button>
          ))}
        </div>

        <button
          onClick={onClose}
          className="mt-3 w-full rounded-lg border border-[#e4e7f0] py-2 text-sm font-medium text-[#334155] hover:bg-[#f4f6fb]"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
