import { useEffect, useState } from "react";
import type { InterestOut, TopicOut } from "../api/types";

interface InterestsRailProps {
  topics: TopicOut[];
  interests: InterestOut[];
  interestsLoaded: boolean;
  saving: boolean;
  error: string | null;
  devMode: boolean;
  onOpenCompose: () => void;
  onSaveInterests: (topicIds: number[]) => Promise<void>;
}

export function InterestsRail({
  topics,
  interests,
  interestsLoaded,
  saving,
  error,
  devMode,
  onOpenCompose,
  onSaveInterests,
}: InterestsRailProps) {
  const [selected, setSelected] = useState<number[]>([]);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setSelected(interests.map((i) => i.topic_id));
    setDirty(false);
  }, [interests]);

  const affinityByTopic = new Map(interests.map((i) => [i.topic_id, i.affinity]));
  const minRequired = interests.length > 0 ? 0 : 3;
  const validCount = selected.length >= minRequired && selected.length <= 10;

  function toggle(topicId: number) {
    setDirty(true);
    setSelected((prev) =>
      prev.includes(topicId)
        ? prev.filter((id) => id !== topicId)
        : prev.length < 10
          ? [...prev, topicId]
          : prev,
    );
  }

  return (
    <aside className="right-rail" aria-label="Community info and topics">
      <section className="side-card">
        <div className="side-card-banner" aria-hidden="true" />
        <div className="side-card-body">
          <h2 className="side-card-title">About MYLOB</h2>
          <p className="side-card-copy">
            A calm campus feed for sharing projects, course notes, questions, events, and study
            groups across eight hubs.
          </p>
          <div className="side-stats">
            <div>
              <div className="side-stat-num">8</div>
              <div className="side-stat-label">Hubs</div>
            </div>
            <div>
              <div className="side-stat-num">{topics.length || 8}</div>
              <div className="side-stat-label">Topics</div>
            </div>
            <div>
              <div className="side-stat-num">{interests.length}</div>
              <div className="side-stat-label">Selected</div>
            </div>
          </div>
          <button
            type="button"
            className="btn btn--primary btn--full"
            onClick={onOpenCompose}
          >
            Create Post
          </button>
        </div>
      </section>

      <section className="side-card">
        <div className="side-card-body">
          <h2 className="side-card-title">Your topics</h2>
          <p className="side-card-copy">
            {!interestsLoaded
              ? "Loading your saved topics..."
              : `Pick ${minRequired > 0 ? "3 to 10" : "up to 10"} topics to shape what shows up first in your home feed.`}
          </p>

          {error && (
            <div className="notice notice--err" style={{ marginBottom: 10, marginTop: 0 }}>
              {error}
            </div>
          )}

          <div className="topic-grid">
            {topics.map((topic) => {
              const isSelected = selected.includes(topic.id);
              const aff = affinityByTopic.get(topic.id);
              return (
                <button
                  key={topic.id}
                  type="button"
                  className={`topic-option ${isSelected ? "topic-option--selected" : ""}`}
                  onClick={() => toggle(topic.id)}
                  aria-pressed={isSelected}
                >
                  <span className="topic-option-left">
                    <span className={`topic-check ${isSelected ? "topic-check--on" : ""}`} aria-hidden="true">
                      {isSelected && (
                        <svg width="10" height="10" viewBox="0 0 12 12" fill="none">
                          <path d="M2.2 6.2l2.5 2.5L9.8 3.6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      )}
                    </span>
                    <span className="topic-option-name">{topic.name}</span>
                  </span>
                  {devMode && (
                    <span className="topic-option-aff">
                      {aff !== undefined ? aff.toFixed(3) : isSelected ? "new 0.600" : "—"}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div className="side-card-footer">
            <span className="count-label">{selected.length} selected</span>
            <button
              type="button"
              className="btn btn--sm btn--primary"
              disabled={!validCount || saving || (!dirty && interests.length > 0)}
              onClick={() => void onSaveInterests(selected)}
            >
              {saving ? "Saving..." : "Save topics"}
            </button>
          </div>
        </div>
      </section>

      {devMode && (
        <section className="side-card side-card--dev">
          <div className="side-card-body">
            <h2 className="side-card-title side-card-title--dev">Algorithm weights</h2>
            <p className="side-card-copy">
              Linear score over 14-day candidates (followed authors, topic matches, trending):
            </p>
            <ul className="formula-list">
              <li className="formula-item">
                <span>Interest match</span>
                <span className="formula-weight">0.40</span>
              </li>
              <li className="formula-item">
                <span>Recency (48h half-life)</span>
                <span className="formula-weight">0.25</span>
              </li>
              <li className="formula-item">
                <span>Log-damped engagement</span>
                <span className="formula-weight">0.20</span>
              </li>
              <li className="formula-item">
                <span>Follow affinity</span>
                <span className="formula-weight">0.15</span>
              </li>
            </ul>
          </div>
        </section>
      )}
    </aside>
  );
}
