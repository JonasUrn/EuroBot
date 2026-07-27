'use client';

import { useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar';
import { ConversationList } from '@/components/sidebar';
import { ChatWindow } from '@/components/chat';
import { ProtectedRoute } from '@/components/auth';
import { ChatInitializer } from '@/components/chat';
import { CompanySelectModal } from '@/components/sidebar';
import { Button } from '@/components/ui';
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
    <div className="flex h-[100dvh] gap-3.5 overflow-hidden bg-[var(--bg)] p-4">
      {showCompanyModal && (
        <CompanySelectModal
          companies={companies}
          onSelect={handleCompanySelect}
          onClose={() => setShowCompanyModal(false)}
        />
      )}

      <Sidebar onNewChat={handleNewChat} />

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]">
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-[var(--border-soft)] px-3.5 py-2.5 md:hidden">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setShowMobileMenu((value) => !value)}
          >
            Your questions
          </Button>
          <Button size="sm" onClick={() => void handleNewChat()}>
            Ask something new
          </Button>
        </div>

        {showMobileMenu && (
          <div className="max-h-64 shrink-0 overflow-y-auto border-b border-[var(--border-soft)] px-2.5 py-2 md:hidden">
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
