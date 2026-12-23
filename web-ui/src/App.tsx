import { useEffect, useState, type ReactNode } from "react";
import Agents from "./Agents";
import { api, ApiError, type Assessment, type User } from "./api";
import AssessmentPage from "./AssessmentPage";
import AssessmentTable from "./AssessmentTable";
import Catalog from "./Catalog";
import Dashboard from "./Dashboard";
import ExecutionPage from "./ExecutionPage";
import Login from "./Login";
import NewAssessment from "./NewAssessment";
import { Card, Message, Page, useData } from "./ui";

/** The part of the address after "#/", for example ["assessments", "<id>", "report"]. */
function useRoute(): string[] {
  const read = () => window.location.hash.replace(/^#\/?/, "").split("/");
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const update = () => setRoute(read());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

export default function App() {
  const [user, setUser] = useState<User | null>();
  const [firstStart, setFirstStart] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<User>("GET", "/auth/me").then(setUser, async (e: ApiError) => {
      if (e.status !== 401) return setError(e.message);
      try {
        setFirstStart(!(await api<{ admin_exists: boolean }>("GET", "/setup")).admin_exists);
        setUser(null);
      } catch (e) {
        setError((e as Error).message);
      }
    });
  }, []);

  if (error) return <main className="login"><Message kind="error">{error}</Message></main>;
  if (user === undefined) return null;
  if (user === null) return <Login firstStart={firstStart} onLogin={setUser} />;
  return <Shell user={user} />;
}

const MENU = [["", "Dashboard"], ["agents", "Agents"], ["tests", "Test Catalog"], ["assessments", "Assessments"], ["reports", "Reports"]];

function Shell({ user }: { user: User }) {
  const [page, id, tab] = useRoute();
  const isAdmin = user.role === "ADMIN";
  const offset = -new Date().getTimezoneOffset();
  const utc = `UTC${offset < 0 ? "−" : "+"}${String(Math.floor(Math.abs(offset) / 60)).padStart(2, "0")}:${String(Math.abs(offset) % 60).padStart(2, "0")}`;
  const logout = () => api("POST", "/auth/logout").finally(() => window.location.reload());

  let content: ReactNode = <Dashboard />;
  if (page === "agents") content = <Agents isAdmin={isAdmin} />;
  if (page === "tests") content = <Catalog isAdmin={isAdmin} />;
  if (page === "reports") content = <Assessments reportsOnly />;
  if (page === "assessments" && !id) content = <Assessments />;
  if (page === "assessments" && id) content = id === "new" ? <NewAssessment /> : <AssessmentPage key={id} id={id} tab={tab} />;
  if (page === "executions" && id) content = <ExecutionPage key={id} id={id} />;

  const current = page === "executions" ? "assessments" : page;
  return (
    <div className="shell">
      <aside>
        <div className="brand">SAGE<small>Simulated Attack Generation and Evaluation</small></div>
        <nav aria-label="Main menu">
          {MENU.map(([path, label]) => <a key={path} href={`#/${path}`} className={current === path ? "current" : ""}>{label}</a>)}
        </nav>
      </aside>
      <div>
        <header className="top">
          <span className="muted">{utc}</span><span>{user.display_name}</span>
          <span className="badge neutral">{isAdmin ? "Administrator" : "Security Analyst"}</span>
          <button onClick={logout}>Log out</button>
        </header>
        <main>{content}</main>
      </div>
    </div>
  );
}

function Assessments({ reportsOnly = false }: { reportsOnly?: boolean }) {
  const { data, error } = useData<Assessment[]>("/assessments", 5000);
  const shown = reportsOnly ? data?.filter((a) => a.status === "COMPLETED") : data;
  return (
    <Page title={reportsOnly ? "Reports" : "Assessments"} sub={reportsOnly && "Reports of completed assessments"}
      actions={!reportsOnly && <a className="button primary" href="#/assessments/new">+ New assessment</a>}>
      <Message kind="error">{error}</Message>
      <Card><AssessmentTable assessments={shown} tab={reportsOnly ? "/report" : ""} /></Card>
    </Page>
  );
}
