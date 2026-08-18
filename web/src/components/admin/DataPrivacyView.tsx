'use client';

import { useEffect, useState } from 'react';
import { orgSettingsApi, type PrivacyPosture } from '@/api';
import { Badge, Card, CardHeader, Spinner } from '@/components/ui';

function Row({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="border-b border-[var(--border-soft)] px-5 py-3.5 last:border-b-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="text-[13px] font-semibold">{label}</span>
        <span className="font-mono text-[12.5px] text-[var(--fg-muted)]">
          {value}
        </span>
      </div>
      <p className="mt-1 text-[12px] leading-[1.6] text-[var(--fg-subtle)]">
        {note}
      </p>
    </div>
  );
}

export function DataPrivacyView() {
  const [posture, setPosture] = useState<PrivacyPosture | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        setPosture(await orgSettingsApi.getPrivacyPosture());
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'This could not be loaded.'
        );
      } finally {
        setIsLoading(false);
      }
    };
    void load();
  }, []);

  if (isLoading) {
    return (
      <div className="flex h-40 items-center justify-center">
        <Spinner size="lg" className="text-[var(--fg-faint)]" />
      </div>
    );
  }

  if (error || !posture) {
    return (
      <p className="max-w-[860px] rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
        {error ?? 'This could not be loaded.'}
      </p>
    );
  }

  return (
    <div className="flex max-w-[860px] flex-col gap-4.5">
      <Card>
        <CardHeader
          title="How long data is kept"
          subtitle="Enforced automatically by the database. These are the numbers to put in your own privacy policy."
        />
        <Row
          label="Chat messages"
          value={`${posture.retention_messages_days} days`}
          note="Message content is deleted automatically after this period."
        />
        <Row
          label="Conversations"
          value={`${posture.retention_conversations_days} days`}
          note="Deliberately longer than messages, so a conversation never outlives its own contents and leaves orphaned records."
        />
        <Row
          label="Notifications"
          value={`${posture.retention_notifications_days} days`}
          note="Includes the short message previews shown to your team."
        />
        <Row
          label="Personal-data vault"
          value={`${posture.retention_pii_token_map_hours} hours`}
          note="Real names, emails and similar details are replaced with placeholders before processing. The mapping back to the real value expires this quickly, after which stored transcripts keep only the placeholders — permanently."
        />
      </Card>

      <Card>
        <CardHeader
          title="What leaves this system"
          subtitle="Which third parties process your customers' messages."
        />
        <div className="px-5 py-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-[13px] font-semibold">
              Personal-data masking
            </span>
            <Badge variant={posture.pii_masking_enabled ? 'sage' : 'clay'}>
              {posture.pii_masking_enabled ? 'On' : 'Off'}
            </Badge>
          </div>
          <p className="mt-2 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
            Personal details are replaced with placeholders <em>before</em> a
            message is sent to the AI model, and restored only in the reply
            shown to your customer. The model provider never receives the real
            values.
          </p>
          <div className="mt-4 grid gap-x-6 gap-y-2 text-[12.5px] sm:grid-cols-2">
            <div>
              <span className="text-[var(--fg-faint)]">Language model</span>
              <p className="mt-0.5 font-mono text-[12px]">
                {posture.model_provider}
              </p>
            </div>
            <div>
              <span className="text-[var(--fg-faint)]">Embeddings</span>
              <p className="mt-0.5 font-mono text-[12px]">
                {posture.embedding_provider}
              </p>
            </div>
          </div>
        </div>
      </Card>

      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="text-[15px] font-semibold">AI content marking</h2>
          <Badge variant="indigo" size="sm" mono>
            {posture.ai_marking_method}
          </Badge>
        </div>
        <p className="mt-2 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
          Every message written by the assistant is stored with a
          machine-readable marker saying a machine produced it, and downloaded
          transcripts carry the same marking. The chat widget also tells your
          customer they are talking to an AI, and offers a route to a human at
          any point. This satisfies EU AI Act Art. 50.
        </p>
      </Card>

      <Card className="p-5">
        <h2 className="text-[15px] font-semibold">
          Your customers&apos; rights
        </h2>
        <p className="mt-2 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
          Anyone using the chat widget can download everything held about them,
          or have it erased, directly from the widget — no request to you and no
          work on your side. Erasure removes their messages, conversations,
          notifications and stored personal details, and leaves a content-free
          record that the deletion happened.
        </p>
        <p className="mt-3 text-[12px] text-[var(--fg-faint)]">
          Privacy policy version currently shown to customers:{' '}
          <span className="font-mono">{posture.policy_version}</span>
        </p>
      </Card>
    </div>
  );
}
