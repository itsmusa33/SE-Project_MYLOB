import { useState, type FormEvent } from "react";
import { ApiError, type MylobApiClient } from "../api/client";

interface AuthWorkspaceProps {
  api: MylobApiClient;
  onAuthenticated: (token: string, email: string) => void;
}

export function AuthWorkspace({ api, onAuthenticated }: AuthWorkspaceProps) {
  const [tab, setTab] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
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

  return (
    <div className="auth-layout">
      <section className="editorial-lead">
        <div className="editorial-kicker">SE-200 · Personalized Feed Subsystem</div>
        <h1 className="editorial-h1">
          A ranked reading stream built around chosen topics and followed authors.
        </h1>
        <p className="editorial-body">
          MYLOB gathers recent posts across eight academic and community hubs, scores each candidate
          by topic affinity, 48-hour recency, engagement, and follow status, then applies diversity
          and seen-post filters before issuing a 60-second cursor page.
        </p>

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
            Sign in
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
            Create account
          </button>
        </div>

        {notice && <div className="notice">{notice}</div>}
        {error && (
          <div className="notice notice--err" role="alert">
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
              placeholder="member@mylob.local"
            />
          </label>

          {tab === "register" && (
            <>
              <label className="field">
                <span className="field-label">
                  <span>Username</span>
                  <span>3–50 chars</span>
                </span>
                <input
                  className="input"
                  type="text"
                  required
                  minLength={3}
                  maxLength={50}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="musa_546230"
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
                  placeholder="Musa Bin Mansha"
                />
              </label>
            </>
          )}

          <label className="field">
            <span className="field-label">
              <span>Password</span>
              {tab === "register" && <span>min 8 chars</span>}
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

          <button type="submit" className="btn btn--primary" disabled={busy}>
            {busy
              ? "Working..."
              : tab === "register"
                ? "Create account & sign in"
                : "Sign in"}
          </button>
        </form>
      </section>
    </div>
  );
}
