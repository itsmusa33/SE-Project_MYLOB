interface MastheadProps {
  authenticated: boolean;
  userEmail: string | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  devMode: boolean;
  onToggleDevMode: () => void;
  onGoHome: () => void;
  onOpenCompose: () => void;
  onSignOut: () => void;
}

function handleLabel(email: string | null): string {
  if (!email) return "";
  return email.includes("@") ? email.split("@")[0] : email;
}

export function Masthead({
  authenticated,
  userEmail,
  searchQuery,
  onSearchChange,
  devMode,
  onToggleDevMode,
  onGoHome,
  onOpenCompose,
  onSignOut,
}: MastheadProps) {
  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button type="button" className="brand-btn" onClick={onGoHome} aria-label="MYLOB Home">
          <svg
            className="brand-icon"
            width="28"
            height="28"
            viewBox="0 0 28 28"
            fill="none"
            aria-hidden="true"
          >
            <rect width="28" height="28" rx="6" fill="#d93a00" />
            <path d="M7.5 19V9h2.6l3.9 5.6L17.9 9h2.6v10h-2.4v-6.1l-3.4 4.8h-1.4l-3.4-4.8V19H7.5z" fill="#fff" />
          </svg>
          <span className="brand-word">mylob</span>
        </button>

        {authenticated ? (
          <div className="navbar-search-wrap">
            <svg
              className="navbar-search-icon"
              width="16"
              height="16"
              viewBox="0 0 20 20"
              fill="none"
              aria-hidden="true"
            >
              <circle cx="9" cy="9" r="5.5" stroke="currentColor" strokeWidth="1.7" />
              <path d="M13.2 13.2L17 17" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
            </svg>
            <input
              type="search"
              className="navbar-search"
              placeholder="Search posts, topics, or u/authors..."
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              aria-label="Search posts"
            />
            {searchQuery && (
              <button
                type="button"
                className="navbar-search-clear"
                onClick={() => onSearchChange("")}
                aria-label="Clear search"
                title="Clear search"
              >
                ×
              </button>
            )}
          </div>
        ) : (
          <div className="navbar-spacer" />
        )}

        <div className="navbar-actions">
          {authenticated && (
            <>
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={onOpenCompose}
              >
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                  <path d="M8 3v10M3 8h10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                </svg>
                Create
              </button>
              {userEmail && (
                <span className="user-pill" title={userEmail}>
                  u/{handleLabel(userEmail)}
                </span>
              )}
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                onClick={onSignOut}
              >
                Log out
              </button>
            </>
          )}

          <button
            type="button"
            className={`dev-toggle ${devMode ? "dev-toggle--on" : ""}`}
            onClick={onToggleDevMode}
            aria-pressed={devMode}
            title="Show ranking and diagnostic details"
          >
            <span className="dev-toggle-track" aria-hidden="true">
              <span className="dev-toggle-thumb" />
            </span>
            <span className="dev-toggle-label">Dev</span>
          </button>
        </div>
      </div>
    </header>
  );
}
