'use client';

import { cn } from '@/lib/cn';
import { OrgSettingsView } from './OrgSettingsView';
import { WidgetSettingsView } from './WidgetSettingsView';
import { SecurityView } from './SecurityView';
import { DataPrivacyView } from './DataPrivacyView';

export type SettingsTab = 'general' | 'widget' | 'security' | 'privacy';

const TABS: { key: SettingsTab; label: string }[] = [
  { key: 'general', label: 'General' },
  { key: 'widget', label: 'Widget' },
  { key: 'security', label: 'Security' },
  { key: 'privacy', label: 'Data & privacy' },
];

interface SettingsViewProps {
  activeTab: SettingsTab;
  onTabChange: (tab: SettingsTab) => void;
  onOpenTeam?: () => void;
}

/**
 * Settings as one page with tabs.
 *
 * The Widget tab is the former standalone "Install on your site" view. It keeps
 * its own sidebar entry because installing the widget is the main onboarding
 * step and burying it a click deeper would hurt; the entry now deep-links to
 * this tab rather than rendering a separate page.
 */
export function SettingsView({
  activeTab,
  onTabChange,
  onOpenTeam,
}: SettingsViewProps) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 md:px-7">
        <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
          Settings
        </h1>
        <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
          Your workspace, the chat widget, and how customer data is handled.
        </p>
        <div
          role="tablist"
          aria-label="Settings sections"
          className="-mb-px flex gap-1 overflow-x-auto pt-4"
        >
          {TABS.map((tab) => {
            const isActive = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => onTabChange(tab.key)}
                className={cn(
                  'shrink-0 cursor-pointer border-b-2 px-3 pb-2.5 text-[13.5px] font-semibold transition-colors',
                  isActive
                    ? 'border-[var(--indigo-deep)] text-[var(--indigo-deep)]'
                    : 'border-transparent text-[var(--fg-subtle)] hover:text-[var(--fg)]'
                )}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {activeTab === 'general' && (
          // Renders its own scroll container and heading; the shared header
          // above already names the page, so it is given no sub-navigation.
          <OrgSettingsView embedded onOpenTeam={onOpenTeam} />
        )}
        {activeTab === 'widget' && <WidgetSettingsView embedded />}
        {activeTab === 'security' && (
          <div className="px-6 pt-6 pb-12 md:px-7">
            <SecurityView />
          </div>
        )}
        {activeTab === 'privacy' && (
          <div className="px-6 pt-6 pb-12 md:px-7">
            <DataPrivacyView />
          </div>
        )}
      </div>
    </div>
  );
}
