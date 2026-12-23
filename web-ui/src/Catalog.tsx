import { useState } from "react";
import { api, type CatalogTest } from "./api";
import { Card, Message, Page, useData } from "./ui";

export default function Catalog({ isAdmin }: { isAdmin: boolean }) {
  const { data, error, reload } = useData<CatalogTest[]>("/tests");
  const [search, setSearch] = useState("");
  const [tactic, setTactic] = useState("");
  const [selected, setSelected] = useState("");
  const [problem, setProblem] = useState("");

  const tactics = [...new Set(data?.flatMap((t) => t.tactics))];
  const shown = data?.filter(
    (t) => (!tactic || t.tactics.includes(tactic)) &&
      `${t.technique_id} ${t.technique_name} ${t.name}`.toLowerCase().includes(search.toLowerCase()),
  );
  const test = data?.find((t) => t.test_guid === selected) ?? shown?.[0];

  async function toggle(t: CatalogTest) {
    try {
      await api("PATCH", `/tests/${t.test_guid}`, { enabled: !t.enabled });
      setProblem("");
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <Page title="Test Catalog" sub={data?.[0] && `${data.length} tests · ${data[0].catalog_version}`}>
      <Message kind="error">{error || problem}</Message>
      <div className="filters">
        <input aria-label="Search tests" placeholder="Search tests or techniques" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Tactic" value={tactic} onChange={(e) => setTactic(e.target.value)}>
          <option value="">All tactics</option>
          {tactics.map((t) => <option key={t}>{t}</option>)}
        </select>
      </div>
      <div className="split">
        <Card>
          {shown?.length === 0 && <p className="muted">No test matches the filters.</p>}
          <div className="scroll"><table>
            <thead><tr><th>Technique</th><th>Test</th><th>Tactics</th><th>Admin</th><th>Enabled</th></tr></thead>
            <tbody>
              {shown?.map((t) => (
                <tr key={t.test_guid} className={t === test ? "selected" : ""}>
                  <td><code>{t.technique_id}</code><br /><span className="muted">{t.technique_name}</span></td>
                  <td><button className="link" onClick={() => setSelected(t.test_guid)}>{t.name}</button></td>
                  <td>{t.tactics.join(", ")}</td>
                  <td>{t.requires_admin ? "Yes" : "No"}</td>
                  <td><input type="checkbox" aria-label={`Enable ${t.name}`} checked={t.enabled} disabled={!isAdmin} onChange={() => toggle(t)} /></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
        {test && (
          <Card title={test.name}>
            <p>{test.description}</p>
            <dl>
              <dt>Technique</dt><dd>{test.technique_id} {test.technique_name}</dd>
              <dt>Atomic Red Team GUID</dt><dd><code>{test.test_guid}</code></dd>
              <dt>Executor</dt><dd>{test.executor === "POWERSHELL" ? "PowerShell" : "Command prompt"}</dd>
              <dt>Cleanup</dt><dd>{test.cleanup_defined ? "Defined" : "Not needed: the test changes nothing"}</dd>
              <dt>Expected evidence</dt><dd>{test.expected_evidence}</dd>
            </dl>
          </Card>
        )}
      </div>
    </Page>
  );
}
