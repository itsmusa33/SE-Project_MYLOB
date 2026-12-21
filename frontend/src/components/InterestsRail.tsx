import { useEffect, useState } from "react";
import type { InterestOut, TopicOut } from "../api/types";

interface InterestsRailProps {
  topics: TopicOut[];
  interests: InterestOut[];
  saving: boolean;
  error: string | null;
  onSaveInterests: (topicIds: number[]) => Promise<void>;
}

export function InterestsRail({
  topics,
  interests,
  saving,
  error,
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
    <aside className="rail" aria-label="Interests and ranking reference">
      <section className="rail-panel">
        <h2 className="rail-heading">Topic interests</h2>
        <p className="rail-copy">
          Select 3–10 topics. Explicit selections start at 0.600 affinity and evolve as you
          click, like, comment, or bookmark.
        </p>

        {error && (
          <div className="notice notice--err" style={{ marginBottom: 12 }}>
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
                <span className="topic-option-name">{topic.name}</span>
                <span className="topic-option-aff">
                  {aff !== undefined ? aff.toFixed(3) : isSelected ? "new 0.600" : "—"}
                </span>
              </button>
            );
          })}
        </div>

        <div className="rail-footer">
          <span className="count-mono">
            {selected.length} / {minRequired}–10 selected
          </span>
          <button
            type="button"
            className="btn btn--sm btn--primary"
            disabled={!validCount || saving || (!dirty && interests.length > 0)}
            onClick={() => void onSaveInterests(selected)}
          >
            {saving ? "Saving..." : "Save interests"}
          </button>
        </div>
      </section>

      <section className="rail-panel">
        <h2 className="rail-heading">Ranking weights</h2>
        <p className="rail-copy">
          Candidates from the last 14 days (followed, topic matches, trending) are scored
          linearly:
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
      </section>
    </aside>
  );
}
