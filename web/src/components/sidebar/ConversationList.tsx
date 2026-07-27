'use client';

import { ConversationItem } from './ConversationItem';
import { Eyebrow, Spinner } from '@/components/ui';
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
        <Spinner className="text-[var(--fg-faint)]" />
      </div>
    );
  }

  if (conversations.length === 0) {
    return (
      <p className="px-3 py-8 text-center text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
        No questions yet.
        <br />
        Ask the first one.
      </p>
    );
  }

  return (
    <div className="flex flex-col">
      <Eyebrow className="mt-2.5 mb-2 ml-2">Your questions</Eyebrow>
      {conversations.map((conversation) => (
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
  );
}
