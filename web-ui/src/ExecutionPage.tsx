import type { ExecutionDetails } from "./api";
import { Card, Message, OutcomeBadge, OUTCOMES, Page, seconds, Simulated, StatusBadge, time, useData } from "./ui";

const CLEANUP: Record<string, string> = { SUCCEEDED: "Succeeded", FAILED: "Failed: check the machine", NOT_DEFINED: "Not needed" };

/** Everything that led to the outcome, so that it can be checked (FR-ANL-31). */
export default function ExecutionPage({ id }: { id: string }) {
  const { data: e, error } = useData<ExecutionDetails>(`/executions/${id}`, 5000);
  if (!e) return <Message kind="error">{error}</Message>;
  const outcome = e.outcome ?? (e.status === "INVALID" ? "INVALID" : null);
  return (
    <Page title={<>{e.test.technique_id} – {e.test.name} {e.simulated && <Simulated />}</>}
      sub={<a href={`#/assessments/${e.assessment_id}`}>← Back to the results</a>}>
      <div className="split even">
        <Card title="Outcome">
          <p>{outcome ? <OutcomeBadge outcome={outcome} /> : <StatusBadge status={e.status} />}{e.rule_no && <span className="muted"> decided by rule {e.rule_no} of 5</span>}</p>
          {outcome && <p>{OUTCOMES[outcome].explanation} {e.invalid_reason && `Reason: ${e.invalid_reason}.`}</p>}
          <dl>
            <dt>Target machine</dt><dd>{e.target}</dd>
            <dt>Tactics</dt><dd>{e.test.tactics.join(", ")}</dd>
            <dt>Test started</dt><dd>{time(e.started_at)}</dd>
            <dt>Test ended</dt><dd>{time(e.ended_at)}</dd>
            <dt>Window closed</dt><dd>{time(e.window_end_at)}</dd>
            <dt>Exit code</dt><dd>{e.exit_code ?? "–"}</dd>
            <dt>Detection time</dt><dd>{seconds(e.detection_time_s)}</dd>
            <dt>Cleanup</dt><dd>{e.cleanup_result ? CLEANUP[e.cleanup_result] : "–"}</dd>
          </dl>
          {e.output_excerpt && <details><summary>Show output</summary><pre>{e.output_excerpt}</pre></details>}
        </Card>
        <Card title={`Matched alerts (${e.alerts.length})`}>
          {e.alerts.length === 0 && <p className="muted">The security platform raised no alert in the test window.</p>}
          {e.alerts.length > 0 && (
            <div className="scroll"><table>
              <thead><tr><th>Time</th><th>Rule</th><th>Level</th><th>Description</th><th>Confidence</th></tr></thead>
              <tbody>{e.alerts.map((a, i) => (
                <tr key={i}>
                  <td>{time(a.alert_time)}</td><td>{a.rule_id}</td><td>{a.rule_level}</td><td>{a.rule_description}</td>
                  <td title="High: the alert names the technique of this test.">{a.confidence === "HIGH" ? "High" : "Medium"}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Card>
      </div>
      <Card title={`Local events of this test (${e.events.length} of ${e.events_collected} collected)`}>
        {e.events.length === 0 && <p className="muted">No event in the local logs belongs to this test.</p>}
        {e.events.length > 0 && (
          <div className="scroll"><table>
            <thead><tr><th>Time</th><th>Channel</th><th>Event ID</th><th>Summary</th></tr></thead>
            <tbody>{e.events.map((ev, i) => (
              <tr key={i}>
                <td>{time(ev.event_time)}</td><td>{shortChannel(ev.channel)}</td><td>{ev.event_code}</td>
                <td><details><summary>{summary(ev.event_data)}</summary><pre>{JSON.stringify(ev.event_data, null, 2)}</pre></details></td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </Card>
    </Page>
  );
}

const shortChannel = (name: string) => name.replace("Microsoft-Windows-", "").replace("/Operational", "");
const summary = (d: Record<string, string>) =>
  d["Threat Name"] ?? d.TargetObject ?? d.CommandLine ?? d.ScriptBlockText?.slice(0, 120) ?? d.Image ?? "Show event data";
