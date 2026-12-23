import { useEffect, useState } from "react";
import { api, type AssessmentResults, type Execution, type Metrics, type Report } from "./api";
import Markdown from "./Markdown";
import {
  Card, duration, Message, Metric, OutcomeBadge, OUTCOMES, Page, percent, seconds, Simulated, StatusBadge, time, useData,
} from "./ui";

export default function AssessmentPage({ id, tab }: { id: string; tab?: string }) {
  const { data, error, reload } = useData<AssessmentResults>(`/assessments/${id}/results`, 3000);
  const [problem, setProblem] = useState("");
  if (!data) return <Message kind="error">{error}</Message>;

  async function act(method: string, path: string, question?: string) {
    if (question && !confirm(question)) return;
    try {
      await api(method, `/assessments/${id}${path}`);
      setProblem("");
      if (method === "DELETE") window.location.hash = "#/assessments";
      else await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }
  const showReport = tab === "report" && data.status === "COMPLETED";

  return (
    <Page
      title={<>{data.name} {data.simulated && <Simulated />}</>}
      sub={<><StatusBadge status={data.status} /> {data.test_count} tests on {data.targets.join(", ")} · started {time(data.started_at)}</>}
      actions={<>
        {data.status === "DRAFT" && <button className="primary" onClick={() => act("POST", "/start")}>Start assessment</button>}
        {data.status === "RUNNING" && (
          <button className="danger" onClick={() => act("POST", "/cancel", "Cancel the remaining tests? The running test finishes and is cleaned up.")}>Cancel assessment</button>
        )}
        {data.status !== "RUNNING" && (
          <button className="danger" onClick={() => act("DELETE", "", `Delete “${data.name}” with all its evidence and reports? This cannot be undone.`)}>Delete</button>
        )}
      </>}
    >
      <Message kind="error">{problem || error}</Message>
      {data.simulated && (
        <Message kind="info">Simulated machine: the events come from the demo scenario. Nothing is executed on a real computer.</Message>
      )}
      {data.status === "COMPLETED" && (
        <nav className="tabs">
          <a className={showReport ? "" : "current"} href={`#/assessments/${id}`}>Results</a>
          <a className={showReport ? "current" : ""} href={`#/assessments/${id}/report`}>Report</a>
        </nav>
      )}
      {showReport ? <ReportTab id={id} /> : <Results data={data} />}
    </Page>
  );
}

function Results({ data }: { data: AssessmentResults }) {
  const m = data.metrics;
  if (data.status === "DRAFT") {
    return <Card><p>This assessment has not been started. Estimated duration for each machine: {duration(data.estimated_seconds)}.</p></Card>;
  }
  const finished = data.executions.filter((e) => ["COMPLETED", "INVALID", "CANCELLED"].includes(e.status)).length;
  return (
    <>
      {m && (
        <div className="metrics">
          <Metric value={percent(m.detection_rate)} label="Detection rate (Prevented + Detected)" />
          <Metric value={percent(m.visibility_rate)} label="Visibility rate (+ Logged Only)" />
          <Metric value={seconds(m.mean_detection_s)} label="Mean detection time" />
          <Metric value={m.counts.INVALID} label="Invalid executions" />
        </div>
      )}
      {!m && (
        <Card>
          <p>{finished} of {data.executions.length} tests finished</p>
          <progress max={data.executions.length} value={finished} aria-label="Finished tests" />
        </Card>
      )}
      <div className={m ? "split" : ""}>
        <Card title="Test executions">
          <div className="scroll"><table>
            <thead><tr><th>#</th><th>Technique</th><th>Test</th><th>Target</th><th>Status</th><th>Outcome</th><th>Detection time</th></tr></thead>
            <tbody>{data.executions.map((e) => <ExecutionRow key={e.execution_id} execution={e} />)}</tbody>
          </table></div>
        </Card>
        {m && <Coverage metrics={m} />}
      </div>
    </>
  );
}

function ExecutionRow({ execution: e }: { execution: Execution }) {
  return (
    <tr>
      <td>{e.position}</td>
      <td><code>{e.test.technique_id}</code></td>
      <td><a href={`#/executions/${e.execution_id}`}>{e.test.name}</a></td>
      <td className="nowrap">{e.target}</td>
      <td>
        {!e.outcome && <StatusBadge status={e.status} />}
        {e.outcome && "Completed"}
        {e.status === "WAITING_ALERTS" && e.window_end_at && <Countdown until={e.window_end_at} />}
        {e.cleanup_result === "FAILED" && <div className="warning">Cleanup failed: check the machine</div>}
      </td>
      <td>{e.outcome ? <OutcomeBadge outcome={e.outcome} /> : e.status === "INVALID" ? <><OutcomeBadge outcome="INVALID" /> {e.invalid_reason}</> : "–"}</td>
      <td>{seconds(e.detection_time_s)}</td>
    </tr>
  );
}

function Countdown({ until }: { until: string }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span className="muted"> {Math.max(0, Math.round((Date.parse(until) - now) / 1000))} s left</span>;
}

/** Outcomes per tactic as bars. The numbers are in the text too, not only in the colors (UI-10). */
function Coverage({ metrics }: { metrics: Metrics }) {
  const kinds = ["PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED"] as const;
  return (
    <Card title="Coverage by tactic">
      {metrics.by_tactic.map((t) => (
        <div className="coverage" key={t.tactic}>
          <div><strong>{t.tactic}</strong><span className="muted">{t.valid} tests · {percent(t.detection_rate)} detected</span></div>
          <div className="bar" aria-hidden="true">
            {kinds.map((k) => t.counts[k] > 0 && <span key={k} className={k.toLowerCase()} style={{ flexGrow: t.counts[k] }} title={`${OUTCOMES[k].label}: ${t.counts[k]}`} />)}
          </div>
          <small className="muted">{kinds.filter((k) => t.counts[k]).map((k) => `${t.counts[k]} ${OUTCOMES[k].label}`).join(", ")}</small>
        </div>
      ))}
      <p className="muted">A technique can belong to several tactics; its test is counted in each of them.</p>
    </Card>
  );
}

function ReportTab({ id }: { id: string }) {
  const { data, error, reload } = useData<Report[]>(`/assessments/${id}/reports`, 3000);
  const [problem, setProblem] = useState("");
  const report = data?.[0];
  async function regenerate() {
    try {
      await api("POST", `/assessments/${id}/reports`);
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }
  return (
    <Card>
      <div className="page-head">
        <p>{report && <><StatusBadge status={report.status} /> {report.type === "AI" ? `AI-assisted (${report.model_name})` : "Template"} · {time(report.requested_at)}</>}</p>
        <button onClick={regenerate} disabled={report?.status === "PENDING"}>Regenerate</button>
      </div>
      <Message kind="error">{error || problem || report?.last_error}</Message>
      {report?.content_md ? <Markdown text={report.content_md} /> : <p className="muted">The report is being written…</p>}
    </Card>
  );
}
