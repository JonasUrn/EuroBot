'use client';

import { useChatContext } from '@/context';
import { useAuth } from '@/context';
import { Button } from '@/components/ui';
import { NewChatButton } from './NewChatButton';
import { ConversationList } from './ConversationList';

interface SidebarProps {
  onNewChat: () => void;
}

export function Sidebar({ onNewChat }: SidebarProps) {
  const {
    conversations,
    conversationsLoading,
    activeConversationId,
    activeConversation,
    setActiveConversationId,
    deleteConversation,
    orgCache,
  } = useChatContext();

  const activeOrgName = activeConversation
    ? orgCache.get(activeConversation.enterprise_id)?.title
    : null;

  const { logout } = useAuth();

  return (
    <aside className="mr-2 hidden h-full w-[290px] flex-col rounded-2xl border border-[#e4e7f0] bg-[#fbfcff] md:flex">
      <div className="flex items-center gap-2 px-5 pb-3 pt-3">
        {/* <Image
          src="/logo.png"
          alt="Flowabot logo"
          width={100}
          height={100}
          className="shrink-0"
        /> */}
        <div>
          <h2 className="text-[26px] font-semibold tracking-[0.12em] text-[#0f172a]">
            Flowabot
          </h2>
          {activeOrgName && (
            <p className="text-xs text-[#64748b]">{activeOrgName}</p>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2 px-4">
        <div className="flex-1">
          <NewChatButton onClick={onNewChat} />
        </div>
      </div>

      <div className="mt-2 border-t border-[#edf0f6]" />

      <div className="flex-1 overflow-y-auto px-3 pb-3 pt-2">
        <ConversationList
          conversations={conversations}
          activeConversationId={activeConversationId}
          isLoading={conversationsLoading}
          orgCache={orgCache}
          onSelect={setActiveConversationId}
          onDelete={deleteConversation}
        />
      </div>

      <div className="border-t border-[#edf0f6] p-3">
        <Button
          onClick={logout}
          variant="ghost"
          className="group flex w-full items-center justify-start gap-2 rounded-2xl border border-[#e7eaf3] bg-white px-3 text-[#334155] transition-all duration-200 hover:border-[#334155] hover:bg-[#334155] hover:text-white"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" y1="12" x2="9" y2="12" />
          </svg>
          <span className="font-medium">Logout</span>
        </Button>
      </div>
    </aside>
  );
}
