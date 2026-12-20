import { useState, type FormEvent } from "react";
import { ApiError, type MylobApiClient } from "../api/client";

interface AuthWorkspaceProps {
  api: MylobApiClient;
  devMode: boolean;
  onAuthenticated: (token: string, email: string) => void;
}

export function AuthWorkspace({ api, devMode, onAuthenticated }: AuthWorkspaceProps) {
  const [tab, setTab] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (tab === "register") {
        await api.register({
          email: email.trim(),
          username: username.trim(),
          display_name: displayName.trim(),
          password,
        });
        const tok = await api.login({ email: email.trim(), password });
        onAuthenticated(tok.access_token, email.trim());
      } else {
        const tok = await api.login({ email: email.trim(), password });
        onAuthenticated(tok.access_token, email.trim());
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  function fillDemoAccount() {
    setTab("login");
    setError(null);
    setEmail("demo@mylob.app");
    setPassword("DemoPassword123!");
  }

  return (
    <div className="auth-layout">
      <section className="auth-intro">
        <h1 className="auth-title">Campus discussions, projects, and notes in one feed.</h1>
        <p className="auth-copy">
          Follow classmates, pick the topics you care about, and browse eight focused hubs — from
          course notes and debugging questions to events and project builds.
        </p>

        <ul className="auth-highlights">
          <li>Eight focused hubs: projects, courses, questions, collaborations, and events.</li>
          <li>Follow people directly and save useful posts for exams or lab work.</li>
          <li>Simple topic controls so your home stream stays relevant to your semester.</li>
        </ul>

        {devMode && (
          <div className="spec-ledger" aria-label="System specification summary">
            <div className="spec-row">
              <span className="spec-key">Scoring</span>
              <span>0.40 Interest + 0.25 Recency (48h half-life) + 0.20 Engagement + 0.15 Follow</span>
            </div>
            <div className="spec-row">
              <span className="spec-key">Diversity</span>
              <span>Max 2 consecutive posts per hub; max 3 posts per author per 20-post window</span>
            </div>
            <div className="spec-row">
              <span className="spec-key">Telemetry</span>
              <span>Asynchronous event bus updates topic affinities and counters on 202 Accepted</span>
            </div>
          </div>
        )}
      </section>

      <section className="auth-card" aria-label="Account access">
        <div className="auth-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "login"}
            className={`auth-tab ${tab === "login" ? "auth-tab--active" : ""}`}
            onClick={() => {
              setTab("login");
              setError(null);
            }}
          >
            Log in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "register"}
            className={`auth-tab ${tab === "register" ? "auth-tab--active" : ""}`}
            onClick={() => {
              setTab("register");
              setError(null);
            }}
          >
            Sign up
          </button>
        </div>

        {error && (
          <div className="notice notice--err" style={{ marginTop: 0, marginBottom: 14 }} role="alert">
            {error}
          </div>
        )}

        <form className="form-stack" onSubmit={handleSubmit}>
          <label className="field">
            <span className="field-label">Email</span>
            <input
              className="input"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>

          {tab === "register" && (
            <>
              <label className="field">
                <span className="field-label">
                  <span>Username</span>
                  <span className="field-hint">3–50 chars</span>
                </span>
                <input
                  className="input"
                  type="text"
                  required
                  minLength={3}
                  maxLength={50}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="your_handle"
                />
              </label>

              <label className="field">
                <span className="field-label">Display name</span>
                <input
                  className="input"
                  type="text"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Your Name"
                />
              </label>
            </>
          )}

          <label className="field">
            <span className="field-label">
              <span>Password</span>
              {tab === "register" && <span className="field-hint">min 8 chars</span>}
            </span>
            <input
              className="input"
              type="password"
              required
              minLength={8}
              autoComplete={tab === "register" ? "new-password" : "current-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          <button type="submit" className="btn btn--primary btn--full" disabled={busy}>
            {busy ? "Working..." : tab === "register" ? "Create account" : "Log in"}
          </button>

          {tab === "login" && (
            <button
              type="button"
              className="btn btn--full"
              onClick={fillDemoAccount}
            >
              Fill demo account
            </button>
          )}
        </form>
      </section>
    </div>
  );
}
