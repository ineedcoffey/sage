import { useEffect, useState } from "react";

type State =
  | { kind: "loading" }
  | { kind: "ok"; body: Record<string, string> }
  | { kind: "error"; message: string; body?: Record<string, string> };

interface Props {
  title: string;
  url: string;
}

export default function HealthCard({ title, url }: Props) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    const check = async () => {
      try {
        const response = await fetch(url, { headers: { Accept: "application/json" } });
        const body = (await response.json()) as Record<string, string>;
        if (cancelled) return;
        setState(response.ok ? { kind: "ok", body } : { kind: "error", message: `HTTP ${response.status}`, body });
      } catch (error) {
        if (!cancelled) setState({ kind: "error", message: (error as Error).message });
      }
    };
    check();
    const timer = setInterval(check, 5000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [url]);

  const label = state.kind === "loading" ? "Checking…" : state.kind === "ok" ? "Healthy" : "Unavailable";

  return (
    <section className={`card card--${state.kind}`} aria-live="polite">
      <header>
        <h2>{title}</h2>
        <span className="badge">{label}</span>
      </header>
      <p className="url">
        GET <code>{url}</code>
      </p>
      {state.kind !== "loading" && "body" in state && state.body && (
        <dl>
          {Object.entries(state.body).map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{String(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      {state.kind === "error" && <p className="error">{state.message}</p>}
    </section>
  );
}
