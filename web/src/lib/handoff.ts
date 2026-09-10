import type { ChatMessage } from '@/types';

/**
 * Whether an assistant message is actually offering to fetch a human.
 *
 * `response_type: 'not_answered'` alone is not the signal. An org in AI-only
 * escalation mode gets the same response type with `answer_type:
 * 'fallback_notice'` -- the bot says it cannot help and the exchange ends
 * there, with no human to hand off to. Treating that as a proposal pops the
 * handoff modal, which replaces the composer and files a ticket into a queue
 * nobody staffs.
 *
 * The `answer_type == null` arm covers messages persisted before the field was
 * stored, where the response type is all there is to go on.
 */
export function isHandoffProposal(
  message: Pick<ChatMessage, 'response_type' | 'answer_type'>
): boolean {
  if (message.answer_type === 'handoff_proposal') return true;
  return (
    message.answer_type == null && message.response_type === 'not_answered'
  );
}
