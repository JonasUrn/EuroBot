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
      <div className="flex h-screen overflow-hidden bg-[#eef1f7] p-2">
        <Sidebar onNewChat={() => void handleNewChat()} />
        <main className="flex-1 overflow-hidden rounded-2xl border border-[#e4e7f0] bg-[#f4f6fb]">
          <ChatWindow
            key={activeConversationId ?? 'none'}
            onNewChat={() => void handleNewChat()}
          />
        </main>
      </div>
    </ProtectedRoute>
  );
}
