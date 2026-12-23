// All calls to core-api go through this file. The session cookie is sent by the browser.

export interface User { user_id: string; username: string; display_name: string; role: "ADMIN" | "ANALYST" }
export interface Agent {
  agent_id: string; host_name: string; platform_name: string; os_version: string; agent_version: string;
  ip_address: string | null; status: "ONLINE" | "OFFLINE" | "BUSY" | "REVOKED"; simulated: boolean;
  last_heartbeat_at: string | null; clock_offset_ms: number | null; sysmon_version: string | null;
  iart_version: string | null;
}
export interface TestInfo { test_guid: string; name: string; technique_id: string; technique_name: string; tactics: string[] }
export interface CatalogTest extends TestInfo {
  description: string; executor: string; requires_admin: boolean; cleanup_defined: boolean;
  expected_evidence: string; est_run_time_s: number; available: boolean; enabled: boolean; catalog_version: string;
}
export type Outcome = "PREVENTED" | "DETECTED" | "LOGGED_ONLY" | "NOT_LOGGED";
export interface Summary {
  counts: Record<Outcome | "INVALID", number>; valid: number; detection_rate: number | null;
  visibility_rate: number | null; mean_detection_s: number | null; max_detection_s: number | null;
}
export interface Metrics extends Summary { by_tactic: (Summary & { tactic: string })[] }
export interface Assessment {
  assessment_id: string; name: string; description: string | null; status: string; created_at: string;
  started_at: string | null; completed_at: string | null; alert_wait_s: number; test_timeout_s: number;
  targets: string[]; simulated: boolean; test_count: number; estimated_seconds: number; metrics: Metrics | null;
}
export interface Execution {
  execution_id: string; position: number; status: string; invalid_reason: string | null; started_at: string | null;
  ended_at: string | null; window_end_at: string | null; outcome: Outcome | null; rule_no: number | null;
  detection_time_s: string | null; cleanup_result: string | null; target: string; simulated: boolean; test: TestInfo;
}
export interface AssessmentResults extends Assessment { executions: Execution[] }
export interface ExecutionDetails extends Execution {
  assessment_id: string; exit_code: number | null; output_excerpt: string | null; events_collected: number;
  alerts: { alert_time: string; rule_id: string; rule_level: number; rule_description: string; confidence: string }[];
  events: { event_time: string; channel: string; event_code: number; event_data: Record<string, string> }[];
}
export interface Report {
  report_id: string; requested_at: string; type: "AI" | "TEMPLATE"; status: "PENDING" | "READY" | "FAILED";
  model_name: string | null; last_error: string | null; content_md: string | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "SAGE Core cannot be reached. Check that it is running, then try again.");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorText(response.status, data?.detail));
  return data as T;
}

// FastAPI answers with a text, or with a list of the fields that are not valid.
function errorText(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d: { loc: string[]; msg: string }) => `${d.loc.at(-1)}: ${d.msg}`).join("; ");
  }
  return `The request failed (HTTP ${status}). Try again.`;
}
