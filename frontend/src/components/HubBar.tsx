import { HUB_CATEGORIES, type HubCategory } from "../api/types";

interface HubBarProps {
  activeHub: HubCategory | null;
  onSelectHub: (hub: HubCategory | null) => void;
}

function hubBadge(short: string): string {
  return short.slice(0, 1).toUpperCase();
}

export function HubBar({ activeHub, onSelectHub }: HubBarProps) {
  return (
    <aside className="left-nav" aria-label="Feeds and hubs">
      <div className="left-nav-group">
        <div className="left-nav-heading">Feeds</div>
        <button
          type="button"
          className={`nav-item ${activeHub === null ? "nav-item--active" : ""}`}
          onClick={() => onSelectHub(null)}
        >
          <span className="nav-icon" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
              <path
                d="M3.5 9.2L10 3.8l6.5 5.4v7.1a.9.9 0 0 1-.9.9h-3.6v-5h-4v5H4.4a.9.9 0 0 1-.9-.9V9.2z"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <span className="nav-label">Home</span>
        </button>
      </div>

      <div className="left-nav-divider" />

      <div className="left-nav-group">
        <div className="left-nav-heading">Hubs</div>
        {HUB_CATEGORIES.map((hub) => {
          const active = activeHub === hub.value;
          return (
            <button
              key={hub.value}
              type="button"
              className={`nav-item ${active ? "nav-item--active" : ""}`}
              onClick={() => onSelectHub(hub.value)}
            >
              <span className={`nav-badge ${active ? "nav-badge--active" : ""}`} aria-hidden="true">
                {hubBadge(hub.short)}
              </span>
              <span className="nav-label">{hub.slug}</span>
            </button>
          );
        })}
      </div>
    </aside>
  );
}
