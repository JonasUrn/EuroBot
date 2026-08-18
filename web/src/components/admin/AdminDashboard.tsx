'use client';

import { useState, useEffect, type ReactNode } from 'react';
import { conversationsApi, orgSettingsApi } from '@/api';
import { useAuth } from '@/context';
import { cn } from '@/lib/cn';
import { Avatar, Eyebrow, IconButton } from '@/components/ui';
import { UserSettingsPopover } from '@/components/settings/UserSettingsPopover';
import { OverviewView } from './OverviewView';
import { KnowledgeView } from './KnowledgeView';
import { OrgConversationsView } from './OrgConversationsView';
import { UsersView } from './UsersView';
import { SettingsView, type SettingsTab } from './SettingsView';

export type AdminView =
  | 'overview'
  | 'inbox'
  | 'knowledge'
  | 'install'
  | 'team'
  | 'settings';

type NavItem = {
  key: AdminView;
  label: string;
  icon: ReactNode;
};

const iconProps = {
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.8,
  className: 'h-[17px] w-[17px] shrink-0 opacity-90',
} as const;

const GridIcon = () => (
  <svg {...iconProps}>
    <rect x="3" y="3" width="7" height="7" rx="1.6" />
    <rect x="14" y="3" width="7" height="7" rx="1.6" />
    <rect x="3" y="14" width="7" height="7" rx="1.6" />
    <rect x="14" y="14" width="7" height="7" rx="1.6" />
  </svg>
);

const InboxIcon = () => (
  <svg {...iconProps}>
    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
  </svg>
);

const DocIcon = () => (
  <svg {...iconProps}>
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
    <path d="M14 2v6h6" />
  </svg>
);

const InstallIcon = () => (
  <svg {...iconProps}>
    <rect x="3" y="3" width="18" height="18" rx="2.4" />
    <path d="M3 9h18" />
    <path d="M9 21V9" />
  </svg>
);

const TeamIcon = () => (
  <svg {...iconProps}>
    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="3.4" />
    <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
  </svg>
);

const SettingsIcon = () => (
  <svg {...iconProps}>
    <circle cx="12" cy="12" r="3.2" />
    <path d="M12 3v2.2M12 18.8V21M4.6 7.8l1.9 1.1M17.5 15.1l1.9 1.1M4.6 16.2l1.9-1.1M17.5 8.9l1.9-1.1" />
  </svg>
);

const SUPPORT_NAV: NavItem[] = [
  { key: 'overview', label: 'Overview', icon: <GridIcon /> },
  { key: 'inbox', label: 'Inbox', icon: <InboxIcon /> },
  { key: 'knowledge', label: 'Knowledge', icon: <DocIcon /> },
];

const SETUP_NAV: NavItem[] = [
  { key: 'install', label: 'Install on your site', icon: <InstallIcon /> },
  { key: 'team', label: 'Team', icon: <TeamIcon /> },
  { key: 'settings', label: 'Settings', icon: <SettingsIcon /> },
];

/** Small screens collapse the six sections into four tabs. */
const MOBILE_NAV: NavItem[] = [
  { key: 'inbox', label: 'Inbox', icon: <InboxIcon /> },
  { key: 'overview', label: 'Overview', icon: <GridIcon /> },
  { key: 'knowledge', label: 'Knowledge', icon: <DocIcon /> },
  { key: 'settings', label: 'Settings', icon: <SettingsIcon /> },
];

const ROLE_LABEL: Record<string, string> = {
  owner: 'Owner',
  admin: 'Manages everything',
  employee: 'Answers customers',
};

export function AdminDashboard() {
  const { logout, user } = useAuth();
  // Staff are data subjects too: their account and message data is covered by
  // Art. 15 and 17 exactly like a customer's, and they had no rights UI at
  // all. No language picker here — that governs the assistant's reply
  // language to a customer, which staff do not have.
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [companyTitle, setCompanyTitle] = useState('');
  const [activeView, setActiveView] = useState<AdminView>('overview');
  const [settingsTab, setSettingsTab] = useState<SettingsTab>('general');
  const [waitingCount, setWaitingCount] = useState(0);

  /**
   * `install` and `settings` are two doors into one page. Both resolve to the
   * `settings` view with a different tab preselected, so `activeView` never
   * holds `install` — which keeps the tab the single source of truth and stops
   * switching tabs from fighting the sidebar.
   */
  const navigate = (key: AdminView) => {
    if (key === 'install') {
      setSettingsTab('widget');
      setActiveView('settings');
      return;
    }
    if (key === 'settings') {
      setSettingsTab('general');
      setActiveView('settings');
      return;
    }
    setActiveView(key);
  };

  const workspaceTitle = companyTitle.trim() || 'Your workspace';

  // Counted separately from the inbox so the badge stays honest whatever
  // filters the inbox happens to have applied.
  useEffect(() => {
    let cancelled = false;

    const loadWaitingCount = async () => {
      try {
        const response = await conversationsApi.listOrg(1, 1, 'open');
        if (!cancelled) setWaitingCount(response.total);
      } catch {
        if (!cancelled) setWaitingCount(0);
      }
    };

    void loadWaitingCount();
    const interval = setInterval(() => void loadWaitingCount(), 60_000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [activeView]);

  useEffect(() => {
    let cancelled = false;

    const loadCompanyTitle = async () => {
      if (!user?.enterprise_id) {
        setCompanyTitle('');
        return;
      }

      try {
        const settings = await orgSettingsApi.get();
        if (!cancelled) {
          setCompanyTitle(settings.title);
        }
      } catch {
        if (!cancelled) {
          setCompanyTitle('');
        }
      }
    };

    void loadCompanyTitle();

    return () => {
      cancelled = true;
    };
  }, [user?.enterprise_id]);

  /** Both settings doors highlight by tab, since neither owns `activeView`. */
  const isNavActive = (key: AdminView) => {
    if (key === 'install') {
      return activeView === 'settings' && settingsTab === 'widget';
    }
    if (key === 'settings') {
      return activeView === 'settings' && settingsTab !== 'widget';
    }
    return activeView === key;
  };

  const renderNavButton = (item: NavItem) => {
    const isActive = isNavActive(item.key);
    return (
      <button
        key={item.key}
        type="button"
        onClick={() => navigate(item.key)}
        className={cn(
          'flex w-full cursor-pointer items-center gap-2.5 rounded-[10px] px-2.5 py-2.5 text-left text-[13.5px] font-semibold transition-colors',
          isActive
            ? 'bg-[var(--indigo-tint)] text-[var(--indigo-deep)]'
            : 'text-[#4A453F] hover:bg-[var(--bg)]'
        )}
      >
        {item.icon}
        <span className="truncate">{item.label}</span>
        {item.key === 'inbox' && waitingCount > 0 && (
          <span className="ml-auto min-w-5 rounded-full bg-[var(--amber)] px-1.5 py-0.5 text-center font-mono text-[10.5px] font-medium text-[var(--amber-deep)]">
            {waitingCount}
          </span>
        )}
      </button>
    );
  };

  const renderMainContent = () => {
    switch (activeView) {
      case 'inbox':
        return <OrgConversationsView />;
      case 'knowledge':
        return <KnowledgeView />;
      case 'team':
        return <UsersView />;
      case 'settings':
        return (
          <SettingsView
            activeTab={settingsTab}
            onTabChange={setSettingsTab}
            onOpenTeam={() => setActiveView('team')}
          />
        );
      default:
        return <OverviewView onNavigate={navigate} />;
    }
  };

  return (
    <div className="flex h-[100dvh] overflow-hidden bg-[var(--bg)]">
      <aside className="hidden w-[250px] shrink-0 flex-col border-r border-[var(--border)] bg-[var(--bg-raised)] md:flex">
        <div className="flex items-center gap-3 px-[18px] pt-[18px] pb-4">
          <Avatar
            tone="dark"
            shape="tile"
            initials={workspaceTitle.charAt(0) || 'E'}
            className="h-[34px] w-[34px] rounded-[11px]"
          />
          <div className="min-w-0">
            <p className="truncate text-[14px] font-semibold tracking-[-0.01em]">
              {workspaceTitle}
            </p>
            <Eyebrow className="mt-0.5">EuroBot workspace</Eyebrow>
          </div>
        </div>

        <div className="px-2.5 pt-1.5">
          <Eyebrow className="mb-1.5 ml-2">Support</Eyebrow>
          <div className="flex flex-col gap-0.5">
            {SUPPORT_NAV.map(renderNavButton)}
          </div>
        </div>

        <div className="px-2.5 pt-5">
          <Eyebrow className="mb-1.5 ml-2">Setup</Eyebrow>
          <div className="flex flex-col gap-0.5">
            {SETUP_NAV.map(renderNavButton)}
          </div>
        </div>

        <div className="relative mt-auto border-t border-[var(--border-soft)] px-3 pt-3 pb-3.5">
          {settingsOpen && (
            <div className="absolute right-3 bottom-16 z-30">
              <UserSettingsPopover
                surface="app"
                onClose={() => setSettingsOpen(false)}
                onErased={() => logout()}
              />
            </div>
          )}
          <div className="flex items-center gap-2.5 rounded-xl p-2">
            <Avatar
              role="assistant"
              size="sm"
              initials={(user?.email ?? 'E').charAt(0)}
            />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[12.5px] font-semibold">
                {user?.email ?? ''}
              </p>
              <p className="mt-px text-[11px] text-[var(--fg-subtle)]">
                {ROLE_LABEL[user?.role ?? ''] ?? 'Team member'}
              </p>
            </div>
            <IconButton
              label="Settings"
              size="sm"
              onClick={() => setSettingsOpen((current) => !current)}
              icon={
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  className="h-4 w-4"
                >
                  <circle cx="12" cy="12" r="3" />
                  <path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1" />
                </svg>
              }
            />
            <IconButton
              label="Sign out"
              size="sm"
              onClick={logout}
              icon={
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  className="h-4 w-4"
                >
                  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                  <polyline points="16 17 21 12 16 7" />
                  <line x1="21" y1="12" x2="9" y2="12" />
                </svg>
              }
            />
          </div>
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Mobile top bar — the sidebar is replaced by the tab bar below. */}
        <div className="flex items-center gap-3 border-b border-[var(--border)] bg-[var(--bg-raised)] px-4 py-3 md:hidden">
          <Avatar
            tone="dark"
            shape="tile"
            size="sm"
            initials={workspaceTitle.charAt(0) || 'E'}
          />
          <p className="min-w-0 flex-1 truncate text-[14px] font-semibold">
            {workspaceTitle}
          </p>
          <IconButton
            label="Sign out"
            size="sm"
            onClick={logout}
            icon={
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                className="h-4 w-4"
              >
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
            }
          />
        </div>

        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          {renderMainContent()}
        </div>

        <nav className="flex shrink-0 border-t border-[var(--border-soft)] bg-[var(--bg-raised)] px-2 pt-2.5 pb-4 md:hidden">
          {MOBILE_NAV.map((item) => {
            // Team has no tab of its own on mobile; it is reached from inside
            // Settings. Install is now a Settings tab, so it needs no special
            // case here.
            const isActive =
              activeView === item.key ||
              (item.key === 'settings' && activeView === 'team');
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => navigate(item.key)}
                className={cn(
                  'flex flex-1 cursor-pointer flex-col items-center gap-1 p-1.5',
                  isActive ? 'text-[var(--fg)]' : 'text-[#A9A29A]'
                )}
              >
                {item.icon}
                <span className="text-[10.5px] font-semibold">
                  {item.label}
                </span>
              </button>
            );
          })}
        </nav>
      </main>
    </div>
  );
}
