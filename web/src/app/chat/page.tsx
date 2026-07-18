'use client';

import { useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar';
import { ConversationList } from '@/components/sidebar';
import { ChatWindow } from '@/components/chat';
import { ProtectedRoute } from '@/components/auth';
import { ChatInitializer } from '@/components/chat';
import { CompanySelectModal } from '@/components/sidebar';
import { useChatContext } from '@/context';

function ChatContent() {
  const searchParams = useSearchParams();
  const conversationId = searchParams.get('conversation_id');
  const {
    createConversation,
    orgCache,
    conversations,
    conversationsLoading,
    activeConversationId,
    setActiveConversationId,
    deleteConversation,
    refreshOrgCache,
  } = useChatContext();
  const [showCompanyModal, setShowCompanyModal] = useState(false);
  const [showMobileMenu, setShowMobileMenu] = useState(false);

  const handleNewChat = async () => {
    await refreshOrgCache();
    setShowCompanyModal(true);
  };

  const handleCompanySelect = async (enterprise_id: string) => {
    setShowCompanyModal(false);
    await createConversation(enterprise_id);
  };

  const companies = Array.from(orgCache.values());

  return (
    <div className="flex h-screen overflow-hidden bg-[#eef1f7] p-2">
      {showCompanyModal && (
        <CompanySelectModal
          companies={companies}
          onSelect={handleCompanySelect}
          onClose={() => setShowCompanyModal(false)}
        />
      )}
      <Sidebar onNewChat={handleNewChat} />
      <main className="flex-1 overflow-hidden rounded-2xl border border-[#e4e7f0] bg-[#f4f6fb]">
        <div className="flex items-center justify-between border-b border-[#e4e7f0] bg-white px-3 py-2 md:hidden">
          <button
            type="button"
            onClick={() => setShowMobileMenu((value) => !value)}
            className="rounded-lg border border-[#dbe3f4] px-3 py-2 text-sm font-semibold text-[#334155]"
          >
            Conversations
          </button>
          <button
            type="button"
            onClick={() => void handleNewChat()}
            className="rounded-lg bg-[#1f2937] px-3 py-2 text-sm font-semibold text-white"
          >
            New chat
          </button>
        </div>
        {showMobileMenu && (
          <div className="border-b border-[#e4e7f0] bg-white p-3 md:hidden">
            <ConversationList
              conversations={conversations}
              activeConversationId={activeConversationId}
              isLoading={conversationsLoading}
              orgCache={orgCache}
              onSelect={(id) => {
                setActiveConversationId(id);
                setShowMobileMenu(false);
              }}
              onDelete={deleteConversation}
            />
          </div>
        )}
        <ChatInitializer initialConversationId={conversationId} />
        <ChatWindow
          key={activeConversationId ?? 'none'}
          onNewChat={handleNewChat}
        />
      </main>
    </div>
  );
}

export default function ChatPage() {
  return (
    <ProtectedRoute allowedRoles={['user']}>
      <Suspense>
        <ChatContent />
      </Suspense>
    </ProtectedRoute>
  );
}
