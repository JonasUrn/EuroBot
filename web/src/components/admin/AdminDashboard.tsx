'use client';

import Link from 'next/link';
import {
  useState,
  useRef,
  useEffect,
  useCallback,
  type ReactNode,
} from 'react';
import { orgSettingsApi } from '@/api';
import { useAuth } from '@/context';
import { DocumentUpload } from './DocumentUpload';
import { DocumentList } from './DocumentList';
import { DocumentPreview } from './DocumentPreview';
import { OrgConversationsView } from './OrgConversationsView';
import { UsersView } from './UsersView';
import { OrgSettingsView } from './OrgSettingsView';
import { WidgetSettingsView } from './WidgetSettingsView';
import type { Document } from '@/types';

type MenuItem = {
  key:
    | 'documents'
    | 'conversations'
    | 'users'
    | 'settings'
    | 'roadmap'
    | 'widget';
  label: string;
  icon: ReactNode;
};

export function AdminDashboard() {
  const { logout, user } = useAuth();
  const [companyTitle, setCompanyTitle] = useState('');
  const [menuOpen, setMenuOpen] = useState(true);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [activeView, setActiveView] = useState<
    | 'home'
    | 'documents'
    | 'conversations'
    | 'users'
    | 'settings'
    | 'roadmap'
    | 'widget'
  >('home');
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(
    null
  );
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  // Resizable document panels
  const [leftPct, setLeftPct] = useState(50);
  const containerRef = useRef<HTMLDivElement>(null);
  const isDragging = useRef(false);
  const adminWorkspaceTitle = companyTitle.trim() || 'Company workspace';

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

  const onDividerMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    isDragging.current = true;
  }, []);

  useEffect(() => {
    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging.current || !containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const pct = Math.min(75, Math.max(25, (x / rect.width) * 100));
      setLeftPct(pct);
    };
    const onMouseUp = () => {
      isDragging.current = false;
    };
    document.addEventListener('mousemove', onMouseMove);
    document.addEventListener('mouseup', onMouseUp);
    return () => {
      document.removeEventListener('mousemove', onMouseMove);
      document.removeEventListener('mouseup', onMouseUp);
    };
  }, []);

  const menuItems: MenuItem[] = [
    {
      key: 'conversations',
      label: 'Tickets',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-[18px] w-[18px] shrink-0"
        >
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      ),
    },
    {
      key: 'documents',
      label: 'Documents',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-[18px] w-[18px] shrink-0"
        >
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <path d="M14 2v6h6" />
        </svg>
      ),
    },
    {
      key: 'users',
      label: 'Users',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-[18px] w-[18px] shrink-0"
        >
          <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
          <circle cx="8.5" cy="7" r="3" />
          <path d="M20 8v6" />
          <path d="M23 11h-6" />
        </svg>
      ),
    },
    {
      key: 'roadmap',
      label: 'Roadmap',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-[18px] w-[18px] shrink-0"
        >
          <path d="M4 19V5" />
          <path d="M4 7h12l-2 4 2 4H4" />
        </svg>
      ),
    },
    {
      key: 'widget',
      label: 'Widget',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-[18px] w-[18px] shrink-0"
        >
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <path d="M3 9h18" />
          <path d="M9 21V9" />
        </svg>
      ),
    },
    {
      key: 'settings',
      label: 'Settings',
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-[18px] w-[18px] shrink-0"
        >
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33h-.09a1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09a1.65 1.65 0 0 0-1-1.51h-.09a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15v-.09a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09a1.65 1.65 0 0 0 1.51-1V8.8a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 8.92 4h.09a1.65 1.65 0 0 0 1-1.51V2.4a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51h.09a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.09a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
        </svg>
      ),
    },
  ];

  const handleUploadSuccess = () => setRefreshTrigger((prev) => prev + 1);
  const handleSelectDocument = (doc: Document) => setSelectedDocument(doc);
  const handleClosePreview = () => setSelectedDocument(null);

  const handleMenuSelection = (key: MenuItem['key']) => {
    if (key === 'documents') setActiveView('documents');
    if (key === 'conversations') setActiveView('conversations');
    if (key === 'users') setActiveView('users');
    if (key === 'roadmap') setActiveView('roadmap');
    if (key === 'settings') setActiveView('settings');
    if (key === 'widget') setActiveView('widget');
  };

  const isMenuItemActive = (key: MenuItem['key']) => {
    if (key === 'documents') return activeView === 'documents';
    if (key === 'conversations') return activeView === 'conversations';
    if (key === 'users') return activeView === 'users';
    if (key === 'roadmap') return activeView === 'roadmap';
    if (key === 'settings') return activeView === 'settings';
    if (key === 'widget') return activeView === 'widget';
    return false;
  };

  const renderMainContent = () => {
    if (activeView === 'conversations') {
      return (
        <div className="flex-1 overflow-hidden p-6">
          <OrgConversationsView />
        </div>
      );
    }

    if (activeView === 'users') {
      return (
        <div className="flex-1 overflow-hidden p-6">
          <UsersView />
        </div>
      );
    }

    if (activeView === 'settings') {
      return (
        <div className="flex-1 overflow-hidden p-6">
          <OrgSettingsView />
        </div>
      );
    }

    if (activeView === 'widget') {
      return (
        <div className="flex-1 overflow-y-auto p-6">
          <WidgetSettingsView />
        </div>
      );
    }

    if (activeView === 'roadmap') {
      return (
        <div className="flex-1 overflow-y-auto p-6">
          <div className="mb-5 rounded-lg border border-[#bfdbfe] bg-[#eff6ff] px-4 py-3 text-sm text-[#1d4ed8]">
            Feedback or want to connect with the team? Message{' '}
            support@flowabot.com.
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {[
              {
                title: 'Embeddable website widget',
                body: 'Plug Flowabot directly into any website with a lightweight snippet and launch support instantly.',
              },
              {
                title: 'Conversation learning engine',
                body: 'The chatbot will learn from each conversation and rapidly improve answer quality over time.',
              },
              {
                title: 'Company analytics',
                body: 'Track conversation volume, resolution rates, handoff trends, and performance insights for your team.',
              },
              {
                title: 'Agent handoff upgrades',
                body: 'Smarter routing to the right human agent with richer context shared at handoff.',
              },
              {
                title: 'CRM and helpdesk integrations',
                body: 'Connect Flowabot with your existing support stack and sync conversations automatically.',
              },
              {
                title: 'Multilingual support',
                body: 'Serve customers in multiple languages with localized answers and support workflows.',
              },
            ].map((item) => (
              <div
                key={item.title}
                className="rounded-lg border border-[#dbe3f4] bg-white p-5 shadow-sm"
              >
                <h2 className="text-lg font-semibold text-[#111827]">
                  {item.title}
                </h2>
                <p className="mt-3 text-sm leading-6 text-[#475569]">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      );
    }

    if (activeView === 'home') {
      return (
        <div className="grid flex-1 place-items-center p-6">
          <div className="rounded-2xl border border-white/70 bg-white px-10 py-14 text-center shadow-sm">
            <p className="text-3xl font-semibold text-[#7d7d7d] md:text-4xl">
              Welcome Back!
            </p>
          </div>
        </div>
      );
    }

    // Documents view with resizable panels
    return (
      <div className="flex-1 overflow-hidden p-6">
        <div ref={containerRef} className="flex h-full gap-0 select-none">
          {/* Left panel */}
          <div
            className="flex min-w-0 flex-col gap-4 overflow-hidden"
            style={{ width: `${leftPct}%` }}
          >
            <DocumentUpload onUploadSuccess={handleUploadSuccess} />
            <DocumentList
              key={refreshTrigger}
              onSelectDocument={handleSelectDocument}
              selectedDocumentId={selectedDocument?.id}
            />
          </div>

          {/* Drag divider */}
          <div
            onMouseDown={onDividerMouseDown}
            className="group relative mx-1 flex w-2 shrink-0 cursor-col-resize items-center justify-center"
            title="Drag to resize"
          >
            <div className="h-full w-px bg-[#dbe3f4] transition-colors group-hover:bg-[#5864f2] group-active:bg-[#5864f2]" />
            <div className="absolute flex flex-col gap-1 rounded-full bg-white border border-[#dbe3f4] px-0.5 py-2 shadow-sm group-hover:border-[#5864f2] group-hover:bg-[#eef1ff] transition-colors">
              <span className="block h-1 w-1 rounded-full bg-[#9ca3af] group-hover:bg-[#5864f2]" />
              <span className="block h-1 w-1 rounded-full bg-[#9ca3af] group-hover:bg-[#5864f2]" />
              <span className="block h-1 w-1 rounded-full bg-[#9ca3af] group-hover:bg-[#5864f2]" />
            </div>
          </div>

          {/* Right panel */}
          <div
            className="min-w-0 overflow-hidden"
            style={{ width: `${100 - leftPct}%` }}
          >
            <DocumentPreview
              document={selectedDocument}
              onClose={handleClosePreview}
            />
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-[100dvh] bg-[#eef1f7] md:flex md:h-screen md:overflow-hidden">
      {/* Sidebar */}
      <aside
        className={`border-r border-[#e4e7f0] bg-[#fbfcff] text-[#1f2937] md:flex md:h-full md:flex-col md:transition-[width] md:duration-200 md:overflow-hidden ${
          sidebarCollapsed ? 'md:w-16' : 'md:w-[240px]'
        }`}
      >
        {/* Sidebar header */}
        <div className="flex items-center justify-between border-b border-[#edf0f6] px-4 py-5">
          {!sidebarCollapsed && (
            <Link
              href={`/${user?.enterprise_id ?? ''}/admin`}
              onClick={() => setActiveView('home')}
              className="min-w-0"
            >
              <p className="truncate text-lg font-semibold leading-tight text-[#0f172a]">
                {adminWorkspaceTitle}
              </p>
              <p className="mt-1 text-[11px] font-medium uppercase tracking-wide text-[#64748b]">
                Powered by Flowabot
              </p>
            </Link>
          )}
          {sidebarCollapsed && (
            <Link
              href={`/${user?.enterprise_id ?? ''}/admin`}
              onClick={() => setActiveView('home')}
              className="mx-auto"
              title={adminWorkspaceTitle}
            >
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#eef1ff] text-sm font-semibold text-[#5864f2]">
                {(adminWorkspaceTitle.charAt(0) || 'F').toUpperCase()}
              </span>
            </Link>
          )}
          {/* Collapse toggle — desktop only */}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((v) => !v)}
            className={`hidden md:flex items-center justify-center rounded-md p-1.5 text-[#5864f2] transition-colors hover:bg-[#eef1ff] ${
              sidebarCollapsed ? 'mx-auto' : 'ml-auto'
            }`}
            aria-label={
              sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'
            }
            title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              className={`h-4 w-4 transition-transform ${sidebarCollapsed ? 'rotate-180' : ''}`}
            >
              <polyline points="15 18 9 12 15 6" />
            </svg>
          </button>
        </div>

        {/* Mobile menu toggle */}
        <div className="border-b border-[#edf0f6] md:hidden">
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="flex w-full items-center justify-between px-6 py-4 text-left text-base font-semibold text-[#1f2937]"
          >
            Menu
            <span
              className={`transition-transform ${menuOpen ? 'rotate-180' : ''}`}
            >
              ⌃
            </span>
          </button>
          {menuOpen && (
            <div className="overflow-x-auto px-4 pb-4">
              <div className="flex min-w-max items-center gap-6">
                {menuItems.map((item) => (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => handleMenuSelection(item.key)}
                    className={`flex items-center gap-2 whitespace-nowrap rounded-lg px-2 py-1 text-base font-medium transition-colors ${
                      isMenuItemActive(item.key)
                        ? 'bg-[#e8ecff] text-[#1f2937]'
                        : 'text-[#334155] hover:bg-[#eef1ff]'
                    }`}
                  >
                    <span className="text-[#5864f2]">{item.icon}</span>
                    <span>{item.label}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Desktop nav */}
        <nav className="hidden flex-1 flex-col pt-2 md:flex">
          {menuItems.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => handleMenuSelection(item.key)}
              title={sidebarCollapsed ? item.label : undefined}
              className={`flex items-center gap-3 py-3 text-sm font-medium transition-colors hover:bg-[#eef1ff] cursor-pointer ${
                isMenuItemActive(item.key)
                  ? 'bg-[#e8ecff] text-[#1f2937]'
                  : 'text-[#334155]'
              } ${sidebarCollapsed ? 'justify-center px-0' : 'px-5'}`}
            >
              <span className="text-[#5864f2]">{item.icon}</span>
              {!sidebarCollapsed && item.label}
            </button>
          ))}
        </nav>

        {/* Logout */}
        <div
          className={`hidden md:block md:mt-auto md:border-t md:border-[#edf0f6] ${sidebarCollapsed ? 'px-2 py-4' : 'px-4 py-4'}`}
        >
          <button
            type="button"
            onClick={logout}
            title={sidebarCollapsed ? 'Logout' : undefined}
            className={`group flex w-full items-center gap-2 rounded-2xl border border-[#e7eaf3] bg-white py-2 text-sm font-semibold text-[#334155] transition-all duration-200 hover:border-[#5864f2] hover:bg-[#eef1ff] hover:text-[#334155] cursor-pointer ${
              sidebarCollapsed ? 'justify-center px-0' : 'px-3'
            }`}
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              className="h-[18px] w-[18px] shrink-0"
            >
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16 17 21 12 16 7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
            {!sidebarCollapsed && 'Logout'}
          </button>
        </div>

        {/* Mobile logout */}
        <div className="px-4 py-4 md:hidden">
          <button
            type="button"
            onClick={logout}
            className="flex w-full items-center gap-2 rounded-2xl border border-[#e7eaf3] bg-white px-3 py-2 text-left text-base font-semibold text-[#334155] transition-all duration-200 hover:border-[#5864f2] hover:bg-[#eef1ff] cursor-pointer"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              className="h-4 w-4"
            >
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16 17 21 12 16 7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
            Logout
          </button>
        </div>
      </aside>

      <main className="flex min-h-[calc(100dvh-260px)] flex-1 flex-col bg-[#f4f6fb] md:min-h-0 overflow-hidden">
        {renderMainContent()}
      </main>
    </div>
  );
}
