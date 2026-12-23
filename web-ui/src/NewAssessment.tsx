import { useState, type FormEvent } from "react";
import { api, type Agent, type Assessment, type CatalogTest } from "./api";
import { Card, Message, Page, Simulated, StatusBadge, useData } from "./ui";

/** MVP: all steps on one page. The four-step wizard of the SDD comes in SENG 492. */
export default function NewAssessment() {
  const agents = useData<Agent[]>("/agents", 5000);
  const tests = useData<CatalogTest[]>("/tests");
  const [targets, setTargets] = useState<string[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const toggle = (list: string[], id: string) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  const enabled = tests.data?.filter((t) => t.enabled && t.available) ?? [];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const start = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "start";
    setBusy(true);
    try {
      const created = await api<Assessment>("POST", "/assessments", {
        name: form.get("name"),
        description: form.get("description") || null,
        agent_ids: targets,
        test_guids: chosen,
        alert_wait_s: Number(form.get("alert_wait_s")),
        test_timeout_s: Number(form.get("test_timeout_s")),
      });
      // If the start fails, the draft is already saved; its page shows the reason when started again.
      if (start) await api("POST", `/assessments/${created.assessment_id}/start`).catch((e) => alert(e.message));
      window.location.hash = `#/assessments/${created.assessment_id}`;
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Page title="New assessment">
      <form onSubmit={submit}>
        <Card title="1. Details">
          <label>Name<input name="name" required maxLength={100} /></label>
          <label>Description (optional)<input name="description" maxLength={1000} /></label>
        </Card>
        <Card title="2. Target machines">
          {agents.data?.filter((a) => a.status !== "REVOKED").length === 0 && (
            <p className="muted">No target machines yet. <a href="#/agents">Enroll an agent</a> first.</p>
          )}
          {agents.data?.filter((a) => a.status !== "REVOKED").map((a) => (
            <label className="check" key={a.agent_id}>
              <input type="checkbox" checked={targets.includes(a.agent_id)} onChange={() => setTargets(toggle(targets, a.agent_id))} />
              {a.host_name} <StatusBadge status={a.status} /> {a.simulated && <Simulated />}
            </label>
          ))}
        </Card>
        <Card title={`3. Tests (${chosen.length} selected, run in the order you select them)`}>
          <button type="button" onClick={() => setChosen(enabled.map((t) => t.test_guid))}>Select all</button>
          {enabled.map((t) => (
            <label className="check" key={t.test_guid}>
              <input type="checkbox" checked={chosen.includes(t.test_guid)} onChange={() => setChosen(toggle(chosen, t.test_guid))} />
              <code>{t.technique_id}</code> {t.name}
              {chosen.includes(t.test_guid) && <span className="muted">#{chosen.indexOf(t.test_guid) + 1}</span>}
            </label>
          ))}
        </Card>
        <Card title="4. Settings">
          <div className="row">
            <label>Alert waiting period (30–900 s)<input name="alert_wait_s" type="number" min={30} max={900} defaultValue={180} required /></label>
            <label>Test timeout (30–1800 s)<input name="test_timeout_s" type="number" min={30} max={1800} defaultValue={300} required /></label>
          </div>
          <p className="muted">After each test, SAGE waits this long for alerts from the security platform.</p>
        </Card>
        <Message kind="error">{error || agents.error || tests.error}</Message>
        <div className="actions">
          <button name="action" value="draft" disabled={busy || !targets.length || !chosen.length}>Save as draft</button>
          <button className="primary" name="action" value="start" disabled={busy || !targets.length || !chosen.length}>Start assessment</button>
        </div>
      </form>
    </Page>
  );
}
