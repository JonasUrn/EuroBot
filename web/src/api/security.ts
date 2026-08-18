import { apiClient } from './client';

/**
 * Task E1 breach-detection records, scoped to the caller's own workspace.
 *
 * Read-only by design. Incidents are forensic evidence that Art. 33 was
 * handled, so there is no edit or delete path here or on the server.
 */
export type SecuritySignal =
  | 'bulk_read'
  | 'repeated_export'
  | 'failed_auth_spike'
  | 'cross_tenant_attempt'
  | 'off_hours_admin';

export interface SecurityIncident {
  id: string;
  signal: SecuritySignal;
  /** Awareness time. The 72-hour Art. 33 clock runs from this. */
  detected_at: string;
  event_window_start: string;
  event_window_end: string;
  actor_id: string | null;
  actor_type: string;
  enterprise_id: string | null;
  threshold: number;
  observed_count: number;
  status: 'open' | 'closed';
  /** False means nobody was notified — the webhook was unset or failed. */
  alert_delivered: boolean;
}

export interface SecurityIncidentPage {
  items: SecurityIncident[];
  next_cursor: string | null;
}

/** Counts only. Never identifies the affected people. */
export interface IncidentScope {
  incident_id: string;
  actor_id: string | null;
  window_start: string;
  window_end: string;
  total_records: number;
  distinct_resources: number;
  distinct_enterprises: number;
  records_by_resource_type: Record<string, number>;
}

export const securityApi = {
  listIncidents: (limit = 50) =>
    apiClient<SecurityIncidentPage>(`/security-incidents?limit=${limit}`),

  getScope: (incidentId: string) =>
    apiClient<IncidentScope>(`/security-incidents/${incidentId}/scope`),
};
