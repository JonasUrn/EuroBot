'use client';

import { cn } from '@/lib/cn';
import { Avatar } from '@/components/ui';
import { ThinkingIndicator } from './ThinkingIndicator';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { ChatMessage } from '@/types';

interface MessageBubbleProps {
  message: ChatMessage;
  isStreaming?: boolean;
  variant?: 'default' | 'admin-light';
}

export function MessageBubble({
  message,
  isStreaming,
  variant = 'default',
}: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';
  const isEmployee = message.role === 'employee';

  // Show thinking indicator when streaming but no content yet
  const showThinking = isStreaming && isAssistant && !message.content.trim();

  const isHandoffProposal =
    isAssistant &&
    (message.response_type === 'not_answered' ||
      message.answer_type === 'handoff_proposal');

  const isAdminLight = variant === 'admin-light';
  const messageTime = new Date(message.created_at);
  const markdownLinkClass = isUser
    ? 'text-white underline decoration-white/70 underline-offset-2 hover:decoration-white'
    : 'text-[#4f46e5] underline decoration-[#818cf8] underline-offset-2 hover:decoration-[#4f46e5]';
  const markdownInlineCodeClass = isUser
    ? 'rounded bg-white/20 px-1.5 py-0.5 font-mono text-[0.9em]'
    : 'rounded bg-[#e9ecff] px-1.5 py-0.5 font-mono text-[0.9em]';
  const markdownPreClass = isUser
    ? 'mb-2 overflow-x-auto rounded-lg bg-black/25 px-3 py-2 text-sm last:mb-0'
    : 'mb-2 overflow-x-auto rounded-lg bg-[#eef1ff] px-3 py-2 text-sm last:mb-0';
  const markdownBlockquoteClass = isUser
    ? 'mb-2 border-l-2 border-white/60 pl-3 italic text-white/90 last:mb-0'
    : 'mb-2 border-l-2 border-[#c7d2fe] pl-3 italic text-[#334155] last:mb-0';

  return (
    <div
      className={cn(
        'flex gap-3 px-2 py-2 md:px-4',
        isUser && 'flex-row-reverse'
      )}
    >
      <Avatar
        role={message.role}
        size="md"
        className="shrink-0"
        variant={isAdminLight ? 'admin-light' : 'default'}
      />

      <div
        className={cn(
          'flex max-w-[90%] flex-col md:max-w-[82%]',
          isUser && 'items-end'
        )}
      >
        <div
          className={cn(
            'rounded-2xl border px-4 py-3 text-sm',
            isUser && 'rounded-tr-sm border-[#5f66f8] bg-[#5f66f8] text-white',
            isAssistant &&
              (isAdminLight
                ? 'rounded-tl-sm border-[#dbe3f4] bg-[#f4f7ff] text-[#1f2937]'
                : 'rounded-tl-sm border-transparent bg-transparent px-0 py-0 text-[#0f172a]'),
            isEmployee &&
              'rounded-tl-sm border-[#a7c4ff] bg-[#dbe9ff] text-[#1e3a8a]'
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
                    <p className="mb-2 whitespace-pre-wrap leading-6 last:mb-0">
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
                    <th className="border border-[#c7d2fe] bg-[#eef1ff] px-2 py-1 font-semibold">
                      {children}
                    </th>
                  ),
                  td: ({ children }) => (
                    <td className="border border-[#dbe3f4] px-2 py-1">
                      {children}
                    </td>
                  ),
                }}
              >
                {message.content}
              </ReactMarkdown>
              {isStreaming && message.content && (
                <span className="inline-block w-2 h-4 ml-1 bg-current animate-pulse" />
              )}
            </div>
          )}
        </div>

        {!showThinking && (
          <>
            <span
              className={cn(
                'text-xs mt-1 px-1',
                isAdminLight ? 'text-[#6b7280]' : 'text-foreground-muted'
              )}
            >
              {messageTime.toLocaleTimeString('en-US', {
                hour: 'numeric',
                minute: '2-digit',
              })}
            </span>
            {isHandoffProposal && (
              <span
                className={cn(
                  'text-xs mt-0.5 px-1 flex items-center gap-1',
                  isAdminLight ? 'text-[#6b7280]' : 'text-foreground-muted'
                )}
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="shrink-0"
                >
                  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="4" />
                  <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
                  <path d="M16 3.13a4 4 0 0 1 0 7.75" />
                </svg>
                Bot suggested human support
              </span>
            )}
          </>
        )}
      </div>
    </div>
  );
}
