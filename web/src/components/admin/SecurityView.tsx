'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  securityApi,
  type IncidentScope,
  type SecurityIncident,
  type SecuritySignal,
} from '@/api';
import { useAuth } from '@/context';
import { Badge, Button, Card, CardHeader, Spinner } from '@/components/ui';

/**
 * What each signal means in plain language. The stored record is deliberately
 * just an identifier and a count, so the explanation has to live here — someone
 * reading this page at 2am should not have to look up what `bulk_read` implies.
 */
const SIGNAL_COPY: Record<
  SecuritySignal,
  { label: string; meaning: string; severity: 'high' | 'medium' }
> = {
  cross_tenant_attempt: {
    label: 'Cross-workspace access attempt',
    meaning:
      'Someone signed in to this workspace requested a record belonging to a different workspace. It was refused. This should never happen in normal use.',
    severity: 'high',
  },
  failed_auth_spike: {
    label: 'Repeated failed sign-ins',
    meaning:
      'An unusual number of failed sign-in attempts in a short window. Often a forgotten password; sometimes someone guessing.',
    severity: 'medium',
  },
  bulk_read: {
    label: 'Unusual volume of reads',
    meaning:
      'One account opened far more documents or conversations than usual in a short window.',
    severity: 'medium',
  },
  repeated_export: {
    label: 'Repeated data exports',
    meaning:
      'One account requested a full data export several times in an hour. A single export is a normal right to exercise; a stream of them is not.',
    severity: 'medium',
  },
  off_hours_admin: {
    label: 'Administrator activity outside working hours',
    meaning:
      'A EuroBot administrator account was active outside configured working hours.',
    severity: 'medium',
  },
};

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
}

/** Hours remaining on the GDPR Art. 33 notification deadline. */
function hoursSince(value: string): number {
  return (Date.now() - new Date(value).getTime()) / 3_600_000;
}

function IncidentRow({ incident }: { incident: SecurityIncident }) {
  const [scope, setScope] = useState<IncidentScope | null>(null);
  const [scopeLoading, setScopeLoading] = useState(false);
  const [expanded, setExpanded] = useState(false);

  const copy = SIGNAL_COPY[incident.signal] ?? {
    label: incident.signal,
    meaning: '',
    severity: 'medium' as const,
  };
  const elapsed = hoursSince(incident.detected_at);
  const withinDeadline = elapsed < 72;

  const loadScope = useCallback(async () => {
    if (scope || scopeLoading) return;
    setScopeLoading(true);
    try {
      setScope(await securityApi.getScope(incident.id));
    } catch {
      // Leaving scope null renders the fallback line below; an unavailable
      // scope query must not blank out the incident itself.
    } finally {
      setScopeLoading(false);
    }
  }, [incident.id, scope, scopeLoading]);

  const toggle = () => {
    const next = !expanded;
    setExpanded(next);
    if (next) void loadScope();
  };

  return (
    <div className="border-b border-[var(--border-soft)] last:border-b-0">
      <button
        type="button"
        onClick={toggle}
        className="flex w-full cursor-pointer items-start gap-3.5 px-5 py-4 text-left transition-colors hover:bg-[var(--bg)]"
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13.5px] font-semibold">{copy.label}</span>
            <Badge
              variant={copy.severity === 'high' ? 'clay' : 'amber'}
              size="sm"
            >
              {copy.severity === 'high' ? 'Investigate now' : 'Review'}
            </Badge>
            {!incident.alert_delivered && (
              <Badge variant="outline" size="sm">
                Not alerted
              </Badge>
            )}
          </div>
          <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
            {copy.meaning}
          </p>
          <p className="mt-2 font-mono text-[11px] text-[var(--fg-faint)]">
            {formatDateTime(incident.detected_at)} · {incident.observed_count}{' '}
            events (threshold {incident.threshold})
          </p>
        </div>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          className={`mt-1 h-4 w-4 shrink-0 text-[var(--fg-faint)] transition-transform ${
            expanded ? 'rotate-180' : ''
          }`}
        >
          <polyline points="6 9 12 15 18 9" />
        </svg>
      </button>

      {expanded && (
        <div className="bg-[var(--bg-sunken)] px-5 py-4">
          <div className="grid gap-x-6 gap-y-2 text-[12px] sm:grid-cols-2">
            <div>
              <span className="text-[var(--fg-faint)]">Account involved</span>
              <p className="mt-0.5 font-mono text-[11.5px] break-all">
                {incident.actor_id ?? 'unidentified'}
              </p>
            </div>
            <div>
              <span className="text-[var(--fg-faint)]">Activity window</span>
              <p className="mt-0.5 text-[11.5px]">
                {formatDateTime(incident.event_window_start)} —{' '}
                {formatDateTime(incident.event_window_end)}
              </p>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--bg-raised)] p-3.5">
            <p className="text-[11px] font-semibold tracking-[0.08em] text-[var(--fg-faint)] uppercase">
              How much was touched
            </p>
            {scopeLoading ? (
              <Spinner size="sm" className="mt-2 text-[var(--fg-faint)]" />
            ) : scope ? (
              <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1.5 text-[12.5px]">
                <span>
                  <strong>{scope.total_records}</strong> recorded actions
                </span>
                <span>
                  <strong>{scope.distinct_resources}</strong> distinct records
                </span>
                <span>
                  <strong>{scope.distinct_enterprises}</strong> workspaces
                </span>
              </div>
            ) : (
              <p className="mt-2 text-[12.5px] text-[var(--fg-subtle)]">
                Scope could not be loaded.
              </p>
            )}
            <p className="mt-2.5 text-[11.5px] leading-[1.6] text-[var(--fg-faint)]">
              Counts only. Naming the people involved here would copy the very
              data that may have been exposed into a second place.
            </p>
          </div>

          {copy.severity === 'high' && (
            <p
              className={`mt-3.5 rounded-xl px-3.5 py-3 text-[12px] leading-[1.6] ${
                withinDeadline
                  ? 'bg-[var(--amber)] text-[var(--amber-deep)]'
                  : 'bg-[var(--clay)] text-[var(--clay-deep)]'
              }`}
            >
              {withinDeadline ? (
                <>
                  If personal data was actually exposed, GDPR Art. 33 requires
                  notifying the supervisory authority within 72 hours of
                  detection — about{' '}
                  <strong>{Math.max(0, Math.floor(72 - elapsed))} hours</strong>{' '}
                  remain.
                </>
              ) : (
                <>
                  The 72-hour Art. 33 window since detection has passed. If this
                  was a real exposure and no notification was made, record why.
                </>
              )}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

export function SecurityView() {
  const { user } = useAuth();
  const isOwner = user?.role === 'owner';
  const [incidents, setIncidents] = useState<SecurityIncident[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!isOwner) {
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const page = await securityApi.listIncidents();
      setIncidents(page.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Security activity failed to load.'
      );
    } finally {
      setIsLoading(false);
    }
  }, [isOwner]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!isOwner) {
    return (
      <Card className="p-5">
        <h2 className="text-[15px] font-semibold">Security activity</h2>
        <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
          Only the workspace owner can see security activity. It can name the
          accounts involved in an incident, so it is kept to one person.
        </p>
      </Card>
    );
  }

  return (
    <div className="flex max-w-[860px] flex-col gap-4.5">
      <Card>
        <CardHeader
          title="Security activity"
          subtitle="Unusual access patterns detected in this workspace."
          actions={
            <Button variant="secondary" size="sm" onClick={() => void load()}>
              Refresh
            </Button>
          }
        />
        {isLoading ? (
          <div className="flex h-32 items-center justify-center">
            <Spinner size="lg" className="text-[var(--fg-faint)]" />
          </div>
        ) : error ? (
          <p className="m-5 rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
            {error}
          </p>
        ) : incidents.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <p className="text-[13.5px] font-semibold">Nothing detected</p>
            <p className="mx-auto mt-1.5 max-w-[420px] text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
              No unusual access patterns have been recorded. Monitoring runs
              continuously — there is nothing to switch on.
            </p>
          </div>
        ) : (
          <div>
            {incidents.map((incident) => (
              <IncidentRow key={incident.id} incident={incident} />
            ))}
          </div>
        )}
      </Card>

      <Card className="p-5">
        <h2 className="text-[15px] font-semibold">What is being watched</h2>
        <p className="mt-1.5 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
          Every access to personal data is recorded in a tamper-evident log.
          Patterns that suggest misuse — access attempts across workspace
          boundaries, bursts of failed sign-ins, unusual read volumes, repeated
          exports — raise an incident here and alert the EuroBot operations team
          immediately. Detection is always on and needs no setup from you.
        </p>
        <p className="mt-3 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]">
          The log itself records only who did what to which record, and never
          the contents of a message or document.
        </p>
      </Card>
    </div>
  );
}
