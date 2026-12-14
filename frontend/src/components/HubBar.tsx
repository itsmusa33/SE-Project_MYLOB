import { HUB_CATEGORIES, type HubCategory } from "../api/types";

interface HubBarProps {
  activeHub: HubCategory | null;
  onSelectHub: (hub: HubCategory | null) => void;
}

export function HubBar({ activeHub, onSelectHub }: HubBarProps) {
  return (
    <nav className="hub-bar" aria-label="Hub categories">
      <div className="container hub-list">
        <button
          type="button"
          className={`hub-tab ${activeHub === null ? "hub-tab--active" : ""}`}
          onClick={() => onSelectHub(null)}
        >
          All hubs
        </button>
        {HUB_CATEGORIES.map((hub) => (
          <button
            key={hub.value}
            type="button"
            className={`hub-tab ${activeHub === hub.value ? "hub-tab--active" : ""}`}
            onClick={() => onSelectHub(hub.value)}
          >
            {hub.short}
          </button>
        ))}
      </div>
    </nav>
  );
}
