'use client';

import { ConversationItem } from './ConversationItem';
import { Spinner } from '@/components/ui';
import type { Conversation } from '@/types';
import type { OrgSettingsPublic } from '@/api';

interface ConversationListProps {
  conversations: Conversation[];
  activeConversationId: string | null;
  isLoading: boolean;
  orgCache?: Map<string, OrgSettingsPublic>;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}

export function ConversationList({
  conversations,
  activeConversationId,
  isLoading,
  orgCache,
  onSelect,
  onDelete,
}: ConversationListProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Spinner size="md" />
      </div>
    );
  }

  if (conversations.length === 0) {
    return (
      <div className="px-3 py-8 text-center text-sm text-foreground-muted">
        No conversations yet.
        <br />
        Start a new chat!
      </div>
    );
  }

  const recent = conversations.slice(0, 6);
  const older = conversations.slice(6);

  return (
    <div className="flex flex-col">
      <div className="mb-2 flex items-center justify-between px-2">
        <span className="text-[11px] text-[#94a3b8]">Your conversations</span>
        <button type="button" className="text-[11px] text-[#5f66f8]">
          Clear All
        </button>
      </div>

      <div className="space-y-1">
        {recent.map((conversation) => (
          <ConversationItem
            key={conversation.id}
            conversation={conversation}
            isActive={conversation.id === activeConversationId}
            companyName={orgCache?.get(conversation.enterprise_id)?.title}
            onClick={() => onSelect(conversation.id)}
            onDelete={() => onDelete(conversation.id)}
          />
        ))}
      </div>

      {older.length > 0 && (
        <>
          <div className="mb-2 mt-4 px-2 text-[11px] text-[#94a3b8]">
            Last 7 Days
          </div>
          <div className="space-y-1">
            {older.map((conversation) => (
              <ConversationItem
                key={conversation.id}
                conversation={conversation}
                isActive={conversation.id === activeConversationId}
                companyName={orgCache?.get(conversation.enterprise_id)?.title}
                onClick={() => onSelect(conversation.id)}
                onDelete={() => onDelete(conversation.id)}
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
