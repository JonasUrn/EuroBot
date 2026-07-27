'use client';

import { useParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar';
import { ChatWindow } from '@/components/chat';
import { ProtectedRoute } from '@/components/auth';
import { useChatContext } from '@/context';

export default function ChatPage() {
  const { organization_id } = useParams<{ organization_id: string }>();
  const { createConversation, activeConversationId } = useChatContext();

  const handleNewChat = async () => {
    await createConversation(organization_id);
  };

  return (
    <ProtectedRoute requiredOrgId={organization_id} allowedRoles={['user']}>
      <div className="flex h-[100dvh] gap-3.5 overflow-hidden bg-[var(--bg)] p-4">
        <Sidebar onNewChat={() => void handleNewChat()} />
        <main className="flex min-w-0 flex-1 flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]">
          <ChatWindow
            key={activeConversationId ?? 'none'}
            onNewChat={() => void handleNewChat()}
          />
        </main>
      </div>
    </ProtectedRoute>
  );
}
