interface MastheadProps {
  apiHealthy: boolean | null;
  authenticated: boolean;
  userEmail: string | null;
  debugMode: boolean;
  onToggleDebug: () => void;
  onOpenCompose: () => void;
  onSignOut: () => void;
}

export function Masthead({
  apiHealthy,
  authenticated,
  userEmail,
  debugMode,
  onToggleDebug,
  onOpenCompose,
  onSignOut,
}: MastheadProps) {
  const dotClass =
    apiHealthy === true
      ? "health-dot health-dot--ok"
      : apiHealthy === false
        ? "health-dot health-dot--err"
        : "health-dot";

  return (
    <header className="masthead">
      <div className="container masthead-inner">
        <div className="brand">
          <span className="brand-mark">MYLOB</span>
          <span className="brand-edition">Feed / v1</span>
          <span className="health-pill" title="GET /health">
            <span className={dotClass} aria-hidden="true" />
            {apiHealthy === true ? "API ok" : apiHealthy === false ? "API offline" : "Checking"}
          </span>
        </div>

        {authenticated && (
          <div className="masthead-actions">
            {userEmail && <span className="user-handle">{userEmail}</span>}
            <button
              type="button"
              className={`btn btn--sm ${debugMode ? "btn--active" : ""}`}
              onClick={onToggleDebug}
              aria-pressed={debugMode}
            >
              Score inspector
            </button>
            <button
              type="button"
              className="btn btn--sm btn--primary"
              onClick={onOpenCompose}
            >
              New post
            </button>
            <button
              type="button"
              className="btn btn--sm btn--ghost"
              onClick={onSignOut}
            >
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
