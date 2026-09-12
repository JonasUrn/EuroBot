'use client';

import { useEffect, useState } from 'react';
import {
  conversationsApi,
  documentsApi,
  orgSettingsApi,
  type UsageSummary,
} from '@/api';
import { useAuth } from '@/context';
import {
  Avatar,
  Badge,
  Button,
  Card,
  CardHeader,
  Eyebrow,
  Spinner,
  StatusIndicator,
} from '@/components/ui';
import { UsageMeters } from './UsageDashboard';
import type { AdminView } from './AdminDashboard';
import type { Conversation } from '@/types';

interface Counts {
  waiting: number;
  bot: number;
  withAgent: number;
}

function greeting(hour: number): string {
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

/** "41m" / "3h 20m" since the customer's last message. */
function waitLabel(lastUserMessageAt: string | null | undefined): string {
  if (!lastUserMessageAt) return 'Waiting';
  // Motor returns naive datetimes (no Z/offset) — treat as UTC
  const ts =
    lastUserMessageAt.endsWith('Z') || lastUserMessageAt.includes('+')
      ? lastUserMessageAt
      : `${lastUserMessageAt}Z`;
  const minutes = Math.floor((Date.now() - new Date(ts).getTime()) / 60_000);
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest === 0 ? `${hours}h` : `${hours}h ${rest}m`;
}

function StatCard({
  label,
  value,
  chip,
  chipVariant = 'neutral',
}: {
  label: string;
  value: string | number;
  chip: string;
  chipVariant?: 'neutral' | 'indigo' | 'sage' | 'amber';
}) {
  return (
    <Card className="px-[18px] pt-[18px] pb-4">
      <p className="text-[12.5px] font-medium text-[var(--fg-muted)]">
        {label}
      </p>
      <p className="mt-2.5 font-mono text-[30px] leading-none font-medium tracking-[-0.02em]">
        {value}
      </p>
      <Badge variant={chipVariant} className="mt-3">
        {chip}
      </Badge>
    </Card>
  );
}

export function OverviewView({
  onNavigate,
}: {
  onNavigate: (view: AdminView) => void;
}) {
  const { user } = useAuth();
  const [counts, setCounts] = useState<Counts>({
    waiting: 0,
    bot: 0,
    withAgent: 0,
  });
  const [urgent, setUrgent] = useState<Conversation[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [domains, setDomains] = useState<string[]>([]);
  const [docCount, setDocCount] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    const load = async () => {
      try {
        const [open, bot, withAgent, usageSummary, settings] =
          await Promise.all([
            conversationsApi.listOrg(1, 5, 'open'),
            conversationsApi.listOrg(1, 1, 'bot'),
            conversationsApi.listOrg(1, 1, 'employee'),
            orgSettingsApi.getUsage(),
            orgSettingsApi.get(),
          ]);
        if (cancelled) return;
        setCounts({
          waiting: open.total,
          bot: bot.total,
          withAgent: withAgent.total,
        });
        setUrgent(open.conversations);
        setUsage(usageSummary);
        setDomains(settings.allowed_origins);
      } catch {
        // The stat cards fall back to zeroes; nothing here is actionable.
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const loadDocCount = async () => {
      try {
        const response = await documentsApi.list(1, 1);
        if (!cancelled) setDocCount(response.total);
      } catch {
        if (!cancelled) setDocCount(null);
      }
    };
    void loadDocCount();
    return () => {
      cancelled = true;
    };
  }, []);

  const today = new Date();
  const dateLabel = today.toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  });
  const name = (user?.email ?? '').split('@')[0];
  const longestWait = urgent.length
    ? waitLabel(urgent[urgent.length - 1].last_user_message_at)
    : null;
  const mine = urgent.filter((c) => c.assigned_employee_id === user?.id).length;

  if (isLoading) {
    return (
      <div className="grid flex-1 place-items-center">
        <Spinner size="lg" className="text-[var(--fg-faint)]" />
      </div>
    );
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="max-w-[1100px] px-6 pt-8 pb-12 md:px-10">
        <Eyebrow className="tracking-[0.14em]">{dateLabel}</Eyebrow>
        <h1 className="mt-2 text-[29px] font-semibold tracking-[-0.02em]">
          {greeting(today.getHours())}
          {name ? `, ${name}` : ''}
        </h1>
        <p className="mt-2 max-w-[52ch] text-[15px] leading-[1.55] text-[var(--fg-muted)] text-pretty">
          {counts.waiting === 0
            ? 'Nobody is waiting for a human right now. The bot has handled everything on its own.'
            : `${counts.waiting} ${counts.waiting === 1 ? 'person is' : 'people are'} waiting for a human reply. Everything else the bot has handled on its own.`}
        </p>

        <div className="mt-6 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
          <StatCard
            label="Waiting for a human"
            value={counts.waiting}
            chip={longestWait ? `Longest wait ${longestWait}` : 'All clear'}
            chipVariant={counts.waiting > 0 ? 'amber' : 'sage'}
          />
          <StatCard
            label="Answered by the bot"
            value={counts.bot}
            chip="All time"
            chipVariant="sage"
          />
          <StatCard
            label="With an agent"
            value={counts.withAgent}
            chip={
              mine > 0
                ? `${mine} ${mine === 1 ? 'is' : 'are'} yours`
                : 'None yours'
            }
            chipVariant="indigo"
          />
          <StatCard
            label="Documents in knowledge"
            value={docCount ?? '—'}
            chip={
              usage
                ? `${(usage.storage_used_bytes / 1024 / 1024).toFixed(1)} MB used`
                : 'Storage'
            }
          />
        </div>

        <div className="mt-4.5 grid gap-4.5 lg:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
          <Card>
            <CardHeader
              title="Needs your attention"
              subtitle="The bot could not finish these on its own"
              actions={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => onNavigate('inbox')}
                >
                  Open inbox
                </Button>
              }
            />
            {urgent.length === 0 ? (
              <p className="px-5 py-8 text-center text-[13px] text-[var(--fg-subtle)]">
                Nothing is waiting for a reply.
              </p>
            ) : (
              urgent.map((conversation) => (
                <button
                  key={conversation.id}
                  type="button"
                  onClick={() => onNavigate('inbox')}
                  className="flex w-full cursor-pointer items-center gap-3.5 border-b border-[var(--border-soft)] px-5 py-3.5 text-left transition-colors last:border-b-0 hover:bg-[var(--bg-sunken)]"
                >
                  <Avatar
                    tone="muted"
                    size="sm"
                    initials={(conversation.creator_email ?? '?').charAt(0)}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[13.5px] font-semibold">
                      {conversation.title ?? 'Untitled conversation'}
                    </p>
                    <p className="mt-0.5 truncate font-mono text-[11px] text-[var(--fg-faint)]">
                      {conversation.creator_email ?? 'anonymous visitor'}
                    </p>
                  </div>
                  <Badge variant="amber">
                    {waitLabel(conversation.last_user_message_at)}
                  </Badge>
                </button>
              ))
            )}
          </Card>

          <div className="flex flex-col gap-4.5">
            {usage && (
              <Card className="px-5 pt-[18px] pb-5">
                <h2 className="text-[15px] font-semibold">Trial credit</h2>
                <p className="mt-1 mb-4 text-[12.5px] text-[var(--fg-subtle)]">
                  Estimated, for visibility only
                </p>
                <UsageMeters usage={usage} />
              </Card>
            )}

            <Card className="px-5 pt-[18px] pb-5">
              <div className="flex items-center gap-2.5">
                <StatusIndicator
                  status={domains.length > 0 ? 'online' : 'offline'}
                />
                <h2 className="text-[15px] font-semibold">
                  {domains.length > 0
                    ? 'Chat is live'
                    : 'Chat is not installed'}
                </h2>
              </div>
              <p className="mt-2 text-[13px] leading-[1.6] text-[var(--fg-muted)]">
                {domains.length > 0 ? (
                  <>
                    Running on{' '}
                    <span className="font-mono text-[12px]">
                      {domains[0].replace(/^https?:\/\//, '')}
                    </span>
                    {domains.length > 1 &&
                      ` and ${domains.length - 1} more ${domains.length === 2 ? 'domain' : 'domains'}`}
                    .
                  </>
                ) : (
                  'Add the websites allowed to load your chat, then paste the snippet into your site.'
                )}
              </p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3.5"
                onClick={() => onNavigate('install')}
              >
                Check the setup
              </Button>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
