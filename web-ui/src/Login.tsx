import { useState, type FormEvent } from "react";
import { api, type User } from "./api";
import { Message } from "./ui";

/** First start: create the Administrator (FR-ADM-01). Later: log in (UI-02). */
export default function Login({ firstStart, onLogin }: { firstStart: boolean; onLogin: (user: User) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    try {
      onLogin(await api<User>("POST", firstStart ? "/setup/admin" : "/auth/login", form));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <form className="card" onSubmit={submit}>
        <h1>SAGE</h1>
        <p className="muted">Simulated Attack Generation and Evaluation</p>
        {firstStart && <Message kind="info">First start: create the Administrator account.</Message>}
        <label>User name<input name="username" required maxLength={50} autoComplete="username" autoFocus /></label>
        {firstStart && <label>Display name<input name="display_name" required maxLength={100} /></label>}
        <label>
          Password{firstStart && " (at least 12 characters)"}
          <input name="password" type="password" required minLength={firstStart ? 12 : 1}
            autoComplete={firstStart ? "new-password" : "current-password"} />
        </label>
        <Message kind="error">{error}</Message>
        <button className="primary" disabled={busy}>{firstStart ? "Create account" : "Log in"}</button>
      </form>
    </main>
  );
}
