// Small building blocks that several screens use.
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, type Outcome } from "./api";

/** Loads data and, if refreshMs is given, loads it again in that interval (COM-03). */
export function useData<T>(path: string, refreshMs?: number) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      setData(await api<T>("GET", path));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [path]);
  useEffect(() => {
    void load();
    if (!refreshMs) return;
    const timer = setInterval(load, refreshMs);
    return () => clearInterval(timer);
  }, [load, refreshMs]);
  return { data, error, reload: load };
}

const two = (n: number) => String(n).padStart(2, "0");

/** DD.MM.YYYY HH:MM:SS in the time zone of the browser (UI-11). */
export function time(iso: string | null | undefined): string {
  if (!iso) return "–";
  const d = new Date(iso);
  return `${two(d.getDate())}.${two(d.getMonth() + 1)}.${d.getFullYear()} ${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
}
export const percent = (value: number | null | undefined) => (value == null ? "–" : `${value.toFixed(1)}%`);
export const seconds = (value: number | string | null | undefined) => (value == null ? "–" : `${Number(value).toFixed(1)} s`);
export function duration(total: number): string {
  return total < 60 ? `${total} s` : `about ${Math.round(total / 60)} min`;
}

export const OUTCOMES: Record<Outcome | "INVALID", { label: string; explanation: string }> = {
  PREVENTED: { label: "Prevented", explanation: "A security control blocked the test." },
  DETECTED: { label: "Detected", explanation: "The security platform raised at least one alert." },
  LOGGED_ONLY: { label: "Logged Only", explanation: "Events were recorded, but no alert was raised; a detection rule may be missing." },
  NOT_LOGGED: { label: "Not Logged", explanation: "The test left no trace in the local logs; the logging configuration may be missing it." },
  INVALID: { label: "Invalid", explanation: "The test did not run as intended. It is not part of the rates." },
};

export function OutcomeBadge({ outcome }: { outcome: Outcome | "INVALID" }) {
  const { label, explanation } = OUTCOMES[outcome];
  return <span className={`badge ${outcome.toLowerCase()}`} title={explanation}>{label}</span>;
}

const STATUS: Record<string, string> = {
  PENDING: "Pending", RUNNING: "Running", WAITING_ALERTS: "Waiting for alerts", COLLECTING: "Collecting",
  CLEANING_UP: "Cleaning up", PENDING_CORRELATION: "Pending correlation", COMPLETED: "Completed",
  INVALID: "Invalid", CANCELLED: "Cancelled", DRAFT: "Draft", INTERRUPTED: "Interrupted",
  ONLINE: "Online", OFFLINE: "Offline", BUSY: "Busy", REVOKED: "Revoked", READY: "Ready", FAILED: "Failed",
};
const GOOD = ["ONLINE", "COMPLETED", "READY"];
const ACTIVE = ["RUNNING", "BUSY", "WAITING_ALERTS", "COLLECTING", "CLEANING_UP", "PENDING_CORRELATION"];
const BAD = ["REVOKED", "FAILED"];

export function StatusBadge({ status }: { status: string }) {
  const kind = GOOD.includes(status) ? "good" : ACTIVE.includes(status) ? "active" : BAD.includes(status) ? "bad" : "neutral";
  return <span className={`badge ${kind}`}>{STATUS[status] ?? status}</span>;
}

export const Simulated = () => (
  <span className="badge simulated" title="Demo scenario: nothing was executed on a real machine.">SIMULATED</span>
);

export function Page({ title, sub, actions, children }: { title: ReactNode; sub?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <>
      <div className="page-head">
        <div><h1>{title}</h1>{sub && <p className="muted">{sub}</p>}</div>
        <div className="actions">{actions}</div>
      </div>
      {children}
    </>
  );
}

export const Message = ({ kind, children }: { kind: "error" | "success" | "info"; children: ReactNode }) =>
  children ? <p className={`message ${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</p> : null;

export const Card = ({ title, children }: { title?: ReactNode; children: ReactNode }) => (
  <section className="card">{title && <h2>{title}</h2>}{children}</section>
);

export const Metric = ({ value, label }: { value: ReactNode; label: string }) => (
  <div className="card metric"><strong>{value}</strong><span>{label}</span></div>
);
