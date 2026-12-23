import { useState } from "react";
import { api, type Agent } from "./api";
import { Card, Message, Page, Simulated, StatusBadge, time, useData } from "./ui";

export default function Agents({ isAdmin }: { isAdmin: boolean }) {
  const { data, error, reload } = useData<Agent[]>("/agents", 5000);
  const [token, setToken] = useState<{ token: string; expires_at: string }>();
  const [problem, setProblem] = useState("");

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      setProblem("");
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }
  const enroll = () => run(async () => setToken(await api("POST", "/agents/enrollment-tokens")));
  const revoke = (agent: Agent) => {
    if (confirm(`Revoke ${agent.host_name}? The agent must be enrolled again before it can run tests.`)) {
      void run(() => api("POST", `/agents/${agent.agent_id}/revoke`));
    }
  };

  return (
    <Page title="Agents" sub="Target machines and their state"
      actions={isAdmin && <button className="primary" onClick={enroll}>+ Enroll agent</button>}>
      <Message kind="error">{error || problem}</Message>
      {token && <EnrollDialog token={token} onClose={() => setToken(undefined)} />}
      <Card>
        {data?.length === 0 && <p className="muted">No agents yet. Enroll the first target machine.</p>}
        {data && data.length > 0 && (
          <div className="scroll"><table>
            <thead><tr>
              <th>Host name</th><th>Name in Wazuh</th><th>Status</th><th>Operating system</th><th>IP address</th>
              <th>Last heartbeat</th><th>Clock offset</th><th>Sysmon</th><th>Invoke-ART</th>{isAdmin && <th />}
            </tr></thead>
            <tbody>
              {data.map((a) => (
                <tr key={a.agent_id}>
                  <td className="nowrap">{a.host_name} {a.simulated && <Simulated />}</td>
                  <td className="nowrap">{a.platform_name}</td>
                  <td><StatusBadge status={a.status} /></td>
                  <td>{a.os_version}</td>
                  <td>{a.ip_address ?? "–"}</td>
                  <td>{time(a.last_heartbeat_at)}</td>
                  <td className={Math.abs(a.clock_offset_ms ?? 0) > 2000 ? "warning" : ""}>
                    {a.clock_offset_ms == null ? "–" : `${(a.clock_offset_ms / 1000).toFixed(1).replace("-0.0", "0.0")} s`}
                  </td>
                  <td>{a.sysmon_version ?? "–"}</td>
                  <td>{a.iart_version ?? "–"}</td>
                  {isAdmin && <td>{a.status !== "REVOKED" && <button className="danger" onClick={() => revoke(a)}>Revoke</button>}</td>}
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </Card>
    </Page>
  );
}

function EnrollDialog({ token, onClose }: { token: { token: string; expires_at: string }; onClose: () => void }) {
  const core = window.location.origin;
  return (
    <div className="backdrop">
      <div className="card dialog" role="dialog" aria-modal="true" aria-label="Enroll agent">
        <h2>Enroll agent</h2>
        <p>This token works once and is shown only now. It expires on {time(token.expires_at)}.</p>
        <h3>Real target machine (Windows, PowerShell as Administrator)</h3>
        <Command text={`python -m sage_agent run --core ${core} --token ${token.token}`} />
        <h3>Simulated machine (demo, on the SAGE Core computer)</h3>
        <Command text={`docker compose -f docker-compose.yml -f docker-compose.demo.yml run --rm sim-agent --token ${token.token}`} />
        <div className="actions"><button className="primary" onClick={onClose}>Done</button></div>
      </div>
    </div>
  );
}

function Command({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  // The clipboard only works on localhost or HTTPS; otherwise the user selects the text by hand.
  const copy = () => navigator.clipboard?.writeText(text).then(() => setCopied(true), () => setCopied(false));
  return (
    <div className="command">
      <code>{text}</code>
      <button onClick={copy}>{copied ? "Copied" : "Copy"}</button>
    </div>
  );
}
