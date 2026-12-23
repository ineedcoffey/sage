import type { Agent, Assessment } from "./api";
import AssessmentTable from "./AssessmentTable";
import { Card, Message, Metric, OutcomeBadge, Page, percent, Simulated, useData } from "./ui";

export default function Dashboard() {
  const assessments = useData<Assessment[]>("/assessments", 5000);
  const agents = useData<Agent[]>("/agents", 5000);
  const latest = assessments.data
    ?.filter((a) => a.status === "COMPLETED")
    .sort((a, b) => b.completed_at!.localeCompare(a.completed_at!))[0];
  const online = agents.data?.filter((a) => a.status === "ONLINE" || a.status === "BUSY").length ?? 0;
  const offline = agents.data?.filter((a) => a.status === "OFFLINE").length ?? 0;

  return (
    <Page title="Dashboard" actions={<a className="button primary" href="#/assessments/new">+ New assessment</a>}>
      <Message kind="error">{assessments.error || agents.error}</Message>
      <div className="metrics">
        <Metric value={percent(latest?.metrics?.detection_rate)} label="Detection rate (latest completed)" />
        <Metric value={percent(latest?.metrics?.visibility_rate)} label="Visibility rate (latest completed)" />
        <Metric value={online} label="Agents online" />
        <Metric value={offline} label="Agents offline" />
      </div>
      {latest?.metrics && (
        <Card title={<>Latest: <a href={`#/assessments/${latest.assessment_id}`}>{latest.name}</a> {latest.simulated && <Simulated />}</>}>
          <p className="counts">
            {(["PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED", "INVALID"] as const).map((o) => (
              <span key={o}><OutcomeBadge outcome={o} /> {latest.metrics!.counts[o]}</span>
            ))}
          </p>
        </Card>
      )}
      <Card title="Last assessments"><AssessmentTable assessments={assessments.data?.slice(0, 5)} /></Card>
    </Page>
  );
}
