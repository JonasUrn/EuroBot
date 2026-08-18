'use client';

import { useCallback, useEffect, useState } from 'react';
import { adminApi, type AlertingStatus } from '@/api';
import { Badge, Button, Card, CardHeader, Spinner } from '@/components/ui';

const SIGNAL_LABEL: Record<string, string> = {
  cross_tenant_attempt: 'Cross-workspace access attempt',
  failed_auth_spike: 'Failed sign-in spike',
  bulk_read: 'Bulk reads',
  repeated_export: 'Repeated exports',
  off_hours_admin: 'Off-hours admin activity',
};

function Step({
  number,
  title,
  children,
}: {
  number: number;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex gap-3.5">
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--fg)] font-mono text-[11px] font-medium text-[var(--fg-inverse)]">
        {number}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[13px] font-semibold">{title}</p>
        <div className="mt-1 text-[12.5px] leading-[1.65] text-[var(--fg-subtle)]">
          {children}
        </div>
      </div>
    </div>
  );
}

/**
 * Operator-facing setup for Task E1 breach alerts.
 *
 * Lives in the internal panel rather than a workspace's settings because
 * `SECURITY_ALERT_WEBHOOK_URL` is a deployment-level environment variable that
 * alerts the EuroBot operations team. A customer could not act on it.
 */
export function SecurityAlertingCard() {
  const [status, setStatus] = useState<AlertingStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    delivered: boolean;
    detail: string;
  } | null>(null);

  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      setStatus(await adminApi.getAlertingStatus());
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Alerting status failed to load.'
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      setTestResult(await adminApi.sendTestAlert());
    } catch (err) {
      setTestResult({
        delivered: false,
        detail: err instanceof Error ? err.message : 'The test failed.',
      });
    } finally {
      setTesting(false);
    }
  };

  return (
    <Card>
      <CardHeader
        title="Breach alerting"
        subtitle="Where GDPR Art. 33 incident alerts are delivered."
        actions={
          status?.configured ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              isLoading={testing}
              disabled={testing}
              onClick={() => void handleTest()}
            >
              Send test alert
            </Button>
          ) : undefined
        }
      />

      {isLoading ? (
        <div className="flex h-24 items-center justify-center">
          <Spinner size="lg" className="text-[var(--fg-faint)]" />
        </div>
      ) : error ? (
        <p className="m-5 rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
          {error}
        </p>
      ) : status ? (
        <div className="p-5">
          <div className="flex flex-wrap items-center gap-2.5">
            <Badge variant={status.configured ? 'sage' : 'clay'}>
              {status.configured ? 'Configured' : 'Not configured'}
            </Badge>
            {status.configured && (
              <Badge variant="outline" size="sm" mono>
                {status.channel}
              </Badge>
            )}
          </div>

          {status.configured ? (
            <p className="mt-3 text-[12.5px] leading-[1.65] text-[var(--fg-subtle)]">
              Detected incidents post to the configured {status.channel}{' '}
              channel. Repeat alerts for the same signal and account are
              suppressed for {Math.round(status.cooldown_seconds / 60)} minutes
              so a sustained attack cannot flood the channel — the incident
              record still keeps counting.
            </p>
          ) : (
            <>
              <p className="mt-3 rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.65] text-[var(--clay-deep)]">
                <strong>Nobody is being notified.</strong> Incidents are still
                detected and recorded, with{' '}
                <code className="font-mono">alert_delivered: false</code>, but
                no human is told. GDPR Art. 33&apos;s 72-hour clock starts when
                the organisation becomes <em>aware</em> of a breach — a detector
                whose alerts reach no one produces evidence that you could have
                known.
              </p>

              <div className="mt-4 flex flex-col gap-4">
                <Step number={1} title="Create an incoming webhook">
                  <p>
                    <strong>Slack:</strong>{' '}
                    <a
                      href="https://api.slack.com/apps"
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold underline"
                    >
                      api.slack.com/apps
                    </a>{' '}
                    → Create New App → From scratch → Incoming Webhooks → on →
                    Add New Webhook to Workspace.
                  </p>
                  <p className="mt-1.5">
                    <strong>Discord:</strong> Server settings → Integrations →
                    Webhooks → New Webhook → Copy Webhook URL.
                  </p>
                  <p className="mt-1.5">
                    Point it at a dedicated channel. This one must stay quiet
                    enough that a message in it is worth reading.
                  </p>
                </Step>

                <Step number={2} title="Set the environment variable">
                  <p>
                    Add to the API environment and restart. EuroBot detects
                    Slack vs Discord from the URL, so there is nothing else to
                    configure.
                  </p>
                  <pre className="mt-2 overflow-x-auto rounded-xl border border-[var(--border)] bg-[var(--bg-sunken)] px-3.5 py-2.5 font-mono text-[11.5px]">
                    SECURITY_ALERT_WEBHOOK_URL=https://hooks.slack.com/services/...
                  </pre>
                  <p className="mt-1.5">
                    Treat the URL as a secret — anyone holding it can post to
                    the channel. It is never displayed here.
                  </p>
                </Step>

                <Step number={3} title="Verify and assign an owner">
                  <p>
                    Reload this page and use <strong>Send test alert</strong> to
                    confirm delivery. Then name the person who owns the 72-hour
                    clock in{' '}
                    <code className="font-mono">
                      docs/compliance/incident-response.md
                    </code>
                    . An alert channel nobody owns is not a control.
                  </p>
                </Step>
              </div>
            </>
          )}

          {testResult && (
            <p
              className={`mt-3.5 rounded-xl px-3.5 py-3 text-[12.5px] ${
                testResult.delivered
                  ? 'bg-[var(--sage)] text-[var(--sage-deep)]'
                  : 'bg-[var(--clay)] text-[var(--clay-deep)]'
              }`}
            >
              {testResult.detail}
            </p>
          )}

          <div className="mt-5 border-t border-[var(--border-soft)] pt-4">
            <p className="text-[11px] font-semibold tracking-[0.08em] text-[var(--fg-faint)] uppercase">
              Active thresholds
            </p>
            <div className="mt-2.5 flex flex-col gap-1.5">
              {Object.entries(status.thresholds).map(([signal, threshold]) => (
                <div
                  key={signal}
                  className="flex items-baseline justify-between gap-4 text-[12.5px]"
                >
                  <span>{SIGNAL_LABEL[signal] ?? signal}</span>
                  <span className="font-mono text-[11.5px] text-[var(--fg-muted)]">
                    {threshold} {threshold === 1 ? 'event' : 'events'}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[11.5px] leading-[1.6] text-[var(--fg-faint)]">
              Working hours {status.working_hours} ({status.timezone}) for the
              off-hours signal. Thresholds are deliberately loose starting
              points — tune them in the API environment once there is real
              traffic. See{' '}
              <code className="font-mono">
                docs/compliance/incident-response.md
              </code>
              .
            </p>
          </div>
        </div>
      ) : null}
    </Card>
  );
}
