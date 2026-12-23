import type { Assessment } from "./api";
import { percent, Simulated, StatusBadge, time } from "./ui";

export default function AssessmentTable({ assessments, tab = "" }: { assessments?: Assessment[]; tab?: string }) {
  if (!assessments) return <p className="muted">Loading…</p>;
  if (assessments.length === 0) return <p className="muted">No assessments yet.</p>;
  return (
    <div className="scroll"><table>
      <thead><tr><th>Name</th><th>Status</th><th>Started</th><th>Target machines</th><th>Tests</th><th>Detection rate</th></tr></thead>
      <tbody>
        {assessments.map((a) => (
          <tr key={a.assessment_id}>
            <td><a href={`#/assessments/${a.assessment_id}${tab}`}>{a.name}</a> {a.simulated && <Simulated />}</td>
            <td><StatusBadge status={a.status} /></td>
            <td>{time(a.started_at)}</td>
            <td>{a.targets.join(", ")}</td>
            <td>{a.test_count}</td>
            <td>{percent(a.metrics?.detection_rate)}</td>
          </tr>
        ))}
      </tbody>
    </table></div>
  );
}
