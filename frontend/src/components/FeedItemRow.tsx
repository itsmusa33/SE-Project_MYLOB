import { useState } from "react";
import {
  HUB_CATEGORIES,
  type FeedItemOut,
  type InteractionType,
  type TopicOut,
} from "../api/types";

interface FeedItemRowProps {
  item: FeedItemOut;
  topicById: Map<number, TopicOut>;
  isFollowed: boolean;
  isLiked: boolean;
  isBookmarked: boolean;
  followPending: boolean;
  telemetryNote: string | null;
  onToggleFollow: (authorId: number) => void;
  onInteract: (postId: number, type: InteractionType, remove?: boolean) => void;
}

function formatAge(iso: string): string {
  const diffSec = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

export function FeedItemRow({
  item,
  topicById,
  isFollowed,
  isLiked,
  isBookmarked,
  followPending,
  telemetryNote,
  onToggleFollow,
  onInteract,
}: FeedItemRowProps) {
  const [expanded, setExpanded] = useState(false);

  const hubLabel =
    HUB_CATEGORIES.find((h) => h.value === item.hub_category)?.label ??
    item.hub_category;

  function handleOpen() {
    setExpanded((prev) => !prev);
    onInteract(item.post_id, "CLICK", false);
  }

  return (
    <li className="feed-row">
      <div className="feed-row-top">
        <div className="feed-row-byline">
          <span className="hub-kicker">{hubLabel}</span>
          <span>·</span>
          <span className="author-link">@{item.author.username}</span>
          <span className="timestamp" title={item.created_at}>
            {formatAge(item.created_at)}
          </span>
          <span className="timestamp">#{item.post_id}</span>
        </div>

        <button
          type="button"
          className={`follow-btn ${isFollowed ? "follow-btn--active" : ""}`}
          disabled={followPending}
          onClick={() => onToggleFollow(item.author.id)}
        >
          {isFollowed ? "Following" : "+ Follow"}
        </button>
      </div>

      <button type="button" className="feed-title-btn" onClick={handleOpen}>
        {item.title}
      </button>

      {item.tag_ids.length > 0 && (
        <div className="feed-tags">
          {item.tag_ids.map((tid) => (
            <span key={tid} className="topic-chip">
              {topicById.get(tid)?.name ?? `Topic ${tid}`}
            </span>
          ))}
        </div>
      )}

      <div className="feed-actions">
        <div className="action-group">
          <button
            type="button"
            className={`metric-btn ${isLiked ? "metric-btn--active" : ""}`}
            onClick={() => onInteract(item.post_id, "LIKE", isLiked)}
            aria-pressed={isLiked}
          >
            <span>{isLiked ? "Liked" : "Like"}</span>
            <span className="metric-num">{item.like_count}</span>
          </button>

          <button
            type="button"
            className="metric-btn"
            onClick={() => onInteract(item.post_id, "COMMENT", false)}
          >
            <span>Comment</span>
            <span className="metric-num">{item.comment_count}</span>
          </button>

          <button
            type="button"
            className={`metric-btn ${isBookmarked ? "metric-btn--active" : ""}`}
            onClick={() => onInteract(item.post_id, "BOOKMARK", isBookmarked)}
            aria-pressed={isBookmarked}
          >
            <span>{isBookmarked ? "Saved" : "Bookmark"}</span>
            <span className="metric-num">{item.bookmark_count}</span>
          </button>
        </div>

        {telemetryNote && <span className="telemetry-note">{telemetryNote}</span>}
      </div>

      {expanded && (
        <div className="meta-drawer">
          {item.metadata
            ? JSON.stringify(item.metadata, null, 2)
            : "Click logged (202 Accepted). No JSONB metadata attached to this post."}
        </div>
      )}

      {item.breakdown && (
        <div className="debug-table-wrap" aria-label="Score breakdown">
          <div className="debug-table-head">
            <span>SCORE BREAKDOWN</span>
            <span>
              Sources: {item.sources?.length ? item.sources.join(", ") : "NONE"}
            </span>
          </div>
          <div className="debug-grid">
            <div className="debug-cell">
              <span className="debug-label">Interest ·0.40</span>
              <span className="debug-val">{item.breakdown.interest.toFixed(3)}</span>
            </div>
            <div className="debug-cell">
              <span className="debug-label">Recency ·0.25</span>
              <span className="debug-val">{item.breakdown.recency.toFixed(3)}</span>
            </div>
            <div className="debug-cell">
              <span className="debug-label">Engage ·0.20</span>
              <span className="debug-val">{item.breakdown.engagement.toFixed(3)}</span>
            </div>
            <div className="debug-cell">
              <span className="debug-label">Follow ·0.15</span>
              <span className="debug-val">
                {item.breakdown.follow_affinity.toFixed(3)}
              </span>
            </div>
            <div className="debug-cell">
              <span className="debug-label">Total</span>
              <span className="debug-val debug-val--total">
                {item.breakdown.total.toFixed(4)}
              </span>
            </div>
          </div>
        </div>
      )}
    </li>
  );
}
