'use client';

import { cn } from '@/lib/cn';
import { Avatar } from '@/components/ui';
import { ThinkingIndicator } from './ThinkingIndicator';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { ChatMessage } from '@/types';

/**
 * Who is reading. On `agent` the customer is the other party, so the agent's
 * own replies are the filled ones; on `customer` it is the customer's.
 */
type Surface = 'agent' | 'customer';

interface MessageBubbleProps {
  message: ChatMessage;
  isStreaming?: boolean;
  surface?: Surface;
  /** Tighter avatars and type for the embedded widget. */
  compact?: boolean;
  /** Shown under the bubble — falls back to the role name. */
  authorName?: string;
}

export function MessageBubble({
  message,
  isStreaming,
  surface = 'customer',
  compact = false,
  authorName,
}: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';
  const isEmployee = message.role === 'employee';

  // Show thinking indicator when streaming but no content yet
  const showThinking = isStreaming && isAssistant && !message.content.trim();

  // A rights-command directive is an answer, not a failure to answer, so it
  // must not pick up the "we can connect you to a person" footnote.
  const isRightsDirective =
    message.answer_type === 'data_export_offer' ||
    message.answer_type === 'data_erasure_offer';

  const isHandoffProposal =
    isAssistant &&
    !isRightsDirective &&
    (message.response_type === 'not_answered' ||
      message.answer_type === 'handoff_proposal');

  // The customer's messages always sit on the right — on the agent surface
  // that is the other party, which is what the design shows.
  const alignRight = isUser;

  const bubbleTone = (() => {
    if (surface === 'agent') {
      if (isEmployee)
        return 'bg-[var(--fg)] text-[var(--fg-inverse)] border-[var(--fg)]';
      return 'bg-[var(--bg-raised)] text-[var(--fg)] border-[var(--border-strong)]';
    }
    if (isUser) return 'bg-[var(--indigo)] text-white border-[var(--indigo)]';
    if (isEmployee) return 'bg-[var(--sage)] text-[var(--fg)] border-[#DCE7DA]';
    return 'bg-[var(--bg)] text-[var(--fg)] border-[var(--bg)]';
  })();

  const onFilledBubble =
    (surface === 'agent' && isEmployee) || (surface === 'customer' && isUser);

  const roleName = isUser
    ? surface === 'customer'
      ? 'You'
      : 'Customer'
    : isEmployee
      ? 'Support'
      : 'EuroBot assistant';

  const markdownLinkClass = onFilledBubble
    ? 'underline decoration-white/60 underline-offset-2 hover:decoration-white'
    : 'text-[var(--indigo-deep)] underline underline-offset-2';
  const markdownInlineCodeClass = onFilledBubble
    ? 'rounded bg-white/20 px-1.5 py-0.5 font-mono text-[0.9em]'
    : 'rounded bg-[var(--indigo-tint)] px-1.5 py-0.5 font-mono text-[0.9em]';
  const markdownPreClass = onFilledBubble
    ? 'mb-2 overflow-x-auto rounded-lg bg-black/25 px-3 py-2 text-[0.92em] last:mb-0'
    : 'mb-2 overflow-x-auto rounded-lg bg-[var(--bg)] px-3 py-2 text-[0.92em] last:mb-0';
  const markdownBlockquoteClass = onFilledBubble
    ? 'mb-2 border-l-2 border-white/60 pl-3 italic opacity-90 last:mb-0'
    : 'mb-2 border-l-2 border-[var(--border-strong)] pl-3 italic text-[var(--fg-muted)] last:mb-0';

  return (
    <div
      className={cn(
        'flex gap-2.5',
        compact ? 'mb-3.5' : 'mb-4.5',
        alignRight && 'flex-row-reverse'
      )}
    >
      <Avatar
        role={message.role}
        size={compact ? 'xs' : 'sm'}
        initials={
          isUser && authorName ? authorName.charAt(0) : isUser ? '?' : undefined
        }
      />

      <div
        className={cn(
          'flex max-w-[82%] flex-col',
          alignRight ? 'items-end' : 'items-start'
        )}
      >
        <div
          className={cn(
            'rounded-2xl border px-3.5 py-2.5 leading-[1.6]',
            compact ? 'text-[13px]' : 'text-[13.5px]',
            bubbleTone
          )}
        >
          {showThinking ? (
            <ThinkingIndicator />
          ) : (
            <div className="break-words">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  p: ({ children }) => (
                    <p className="mb-2 leading-[1.6] whitespace-pre-wrap last:mb-0">
                      {children}
                    </p>
                  ),
                  ul: ({ children }) => (
                    <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0">
                      {children}
                    </ul>
                  ),
                  ol: ({ children }) => (
                    <ol className="mb-2 list-decimal space-y-1 pl-5 last:mb-0">
                      {children}
                    </ol>
                  ),
                  li: ({ children }) => (
                    <li className="whitespace-pre-wrap">{children}</li>
                  ),
                  a: ({ href, children }) => (
                    <a
                      href={href}
                      target="_blank"
                      rel="noreferrer noopener"
                      className={markdownLinkClass}
                    >
                      {children}
                    </a>
                  ),
                  blockquote: ({ children }) => (
                    <blockquote className={markdownBlockquoteClass}>
                      {children}
                    </blockquote>
                  ),
                  pre: ({ children }) => (
                    <pre className={markdownPreClass}>{children}</pre>
                  ),
                  code: ({ children, className }) => {
                    const codeText = String(children ?? '').replace(/\n$/, '');
                    const isBlock = codeText.includes('\n');

                    if (isBlock) {
                      return (
                        <code className={cn('font-mono', className)}>
                          {children}
                        </code>
                      );
                    }

                    return (
                      <code className={cn(markdownInlineCodeClass, className)}>
                        {children}
                      </code>
                    );
                  },
                  table: ({ children }) => (
                    <div className="mb-2 overflow-x-auto last:mb-0">
                      <table className="min-w-full border-collapse text-left text-xs">
                        {children}
                      </table>
                    </div>
                  ),
                  th: ({ children }) => (
                    <th className="border border-[var(--border-strong)] bg-[var(--bg-sunken)] px-2 py-1 font-semibold">
                      {children}
                    </th>
                  ),
                  td: ({ children }) => (
                    <td className="border border-[var(--border)] px-2 py-1">
                      {children}
                    </td>
                  ),
                }}
              >
                {message.content}
              </ReactMarkdown>
              {isStreaming && message.content && (
                <span className="ml-1 inline-block h-4 w-2 animate-pulse bg-current align-middle" />
              )}
            </div>
          )}
        </div>

        {!showThinking && (
          <>
            <span className="mt-1.5 text-[11px] text-[var(--fg-faint)]">
              {authorName ?? roleName} ·{' '}
              {new Date(message.created_at).toLocaleTimeString('en-GB', {
                hour: '2-digit',
                minute: '2-digit',
              })}
            </span>
            {isHandoffProposal && (
              <span className="mt-1 flex items-center gap-1.5 text-[11px] text-[var(--fg-faint)]">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  className="h-3 w-3 shrink-0"
                >
                  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="3.4" />
                  <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
                </svg>
                Bot suggested a human
              </span>
            )}
          </>
        )}
      </div>
    </div>
  );
}
