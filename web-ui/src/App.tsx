import HealthCard from "./HealthCard";

// The Reporting Service runs on its own server; its address is set at build time.
const reportingUrl = (import.meta.env.VITE_REPORTING_URL ?? "http://localhost:8081") + "/rs/v1/health";

export default function App() {
  return (
    <main>
      <h1>SAGE – running skeleton</h1>
      <p className="subtitle">Simulated Attack Generation and Evaluation · health of the server components</p>
      <div className="cards">
        <HealthCard title="core-api" url="/api/v1/health" />
        <HealthCard title="reporting-service" url={reportingUrl} />
      </div>
      <footer>Cards refresh every 5 seconds.</footer>
    </main>
  );
}
