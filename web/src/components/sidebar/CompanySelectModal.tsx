'use client';

import { useState } from 'react';
import { Avatar, Button, Input } from '@/components/ui';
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
    <div className="fixed inset-0 z-50 grid place-items-center bg-[rgba(31,29,26,.34)] px-4">
      <div className="animate-eb-fade w-full max-w-sm rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] p-5 shadow-[var(--shadow-overlay)]">
        <h2 className="text-[15px] font-semibold">Who are you asking?</h2>
        <p className="mt-1 mb-3.5 text-[12.5px] text-[var(--fg-subtle)]">
          Pick the company you need help from.
        </p>

        <Input
          type="text"
          placeholder="Search companies"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          autoFocus
        />

        <div className="mt-2.5 max-h-60 overflow-y-auto">
          {filtered.length === 0 && (
            <p className="py-6 text-center text-[12.5px] text-[var(--fg-subtle)]">
              No companies found.
            </p>
          )}
          {filtered.map((company) => (
            <button
              key={company.enterprise_id}
              type="button"
              onClick={() => onSelect(company.enterprise_id)}
              className="flex w-full cursor-pointer items-center gap-2.5 rounded-xl px-2.5 py-2.5 text-left transition-colors hover:bg-[var(--bg-sunken)]"
            >
              <Avatar
                tone="dark"
                shape="tile"
                size="sm"
                initials={company.title.charAt(0)}
              />
              <span className="min-w-0 flex-1 truncate text-[13px] font-semibold">
                {company.title}
              </span>
            </button>
          ))}
        </div>

        <Button variant="secondary" onClick={onClose} className="mt-3.5 w-full">
          Cancel
        </Button>
      </div>
    </div>
  );
}
