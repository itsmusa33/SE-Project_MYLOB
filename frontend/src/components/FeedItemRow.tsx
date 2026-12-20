import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  HUB_CATEGORIES,
  type DisplayFeedItem,
  type HubCategory,
  type InteractionType,
  type PostComment,
  type TopicOut,
} from "../api/types";

interface FeedItemRowProps {
  item: DisplayFeedItem;
  topicById: Map<number, TopicOut>;
  comments: PostComment[];
  isFollowed: boolean;
  isLiked: boolean;
  isBookmarked: boolean;
  followPending: boolean;
  likePending: boolean;
  bookmarkPending: boolean;
  devMode: boolean;
  telemetryNote: string | null;
  onSelectHub: (hub: HubCategory) => void;
  onToggleFollow: (authorId: number) => void;
  onInteract: (postId: number, type: InteractionType, remove?: boolean) => void;
  onAddComment: (postId: number, text: string) => Promise<void>;
}

function formatAge(iso: string): string {
  const diffSec = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

function formatMetaKey(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function formatMetaEntries(meta: Record<string, unknown> | null): [string, string][] {
  if (!meta) return [];
  return Object.entries(meta)
    .filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== "")
    .map(([k, v]) => [formatMetaKey(k), typeof v === "object" ? JSON.stringify(v) : String(v)]);
}

export function FeedItemRow({
  item,
  topicById,
  comments,
  isFollowed,
  isLiked,
  isBookmarked,
  followPending,
  likePending,
  bookmarkPending,
  devMode,
  telemetryNote,
  onSelectHub,
  onToggleFollow,
  onInteract,
  onAddComment,
}: FeedItemRowProps) {
  const [rawOpen, setRawOpen] = useState(false);
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);

  const hubMeta = HUB_CATEGORIES.find((h) => h.value === item.hub_category);
  const hubSlug = hubMeta?.slug ?? item.hub_category.toLowerCase();
  const metaEntries = formatMetaEntries(item.metadata);

  function handleTitleClick() {
    setCommentsOpen((prev) => {
      const opening = !prev;
      if (opening) {
        onInteract(item.post_id, "CLICK", false);
      }
      return opening;
    });
  }

  async function submitComment() {
    const trimmed = draft.trim();
    if (!trimmed || submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    try {
      await onAddComment(item.post_id, trimmed);
      setDraft("");
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  function handleCommentSubmit(e: FormEvent) {
    e.preventDefault();
    void submitComment();
  }

  function handleCommentKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      void submitComment();
    }
  }

  return (
    <article className="post-card">
      <div className="vote-col">
        <button
          type="button"
          className={`vote-btn ${isLiked ? "vote-btn--active" : ""}`}
          disabled={likePending}
          onClick={() => onInteract(item.post_id, "LIKE", isLiked)}
          aria-pressed={isLiked}
          aria-label={isLiked ? "Remove upvote" : "Upvote post"}
          title={isLiked ? "Remove upvote" : "Upvote"}
        >
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            <path
              d="M10 3.5l6.5 7h-3.8v6H7.3v-6H3.5L10 3.5z"
              fill={isLiked ? "currentColor" : "none"}
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </svg>
        </button>
        <span className={`vote-count ${isLiked ? "vote-count--active" : ""}`}>
          {item.like_count}
        </span>
      </div>

      <div className="post-main">
        <div className="post-meta">
          <button
            type="button"
            className="community-link"
            onClick={() => onSelectHub(item.hub_category)}
          >
            {hubSlug}
          </button>
          <span className="meta-dot" aria-hidden="true">•</span>
          <span className="meta-text">Posted by u/{item.author.username}</span>
          <span className="meta-text" title={item.created_at}>
            {formatAge(item.created_at)}
          </span>
          {devMode && <span className="dev-inline-id">#{item.post_id}</span>}
          {item.isOwnPost ? (
            <span className="own-post-pill">Your post</span>
          ) : (
            <button
              type="button"
              className={`follow-pill ${isFollowed ? "follow-pill--active" : ""}`}
              disabled={followPending}
              onClick={() => onToggleFollow(item.author.id)}
            >
              {isFollowed ? "Following" : "Follow"}
            </button>
          )}
        </div>

        <button
          type="button"
          className="post-title-btn"
          onClick={handleTitleClick}
          aria-expanded={commentsOpen}
        >
          {item.title}
        </button>

        {item.body && <p className="post-body-text">{item.body}</p>}

        {item.tag_ids.length > 0 && (
          <div className="post-flairs">
            {item.tag_ids.map((tid) => (
              <span key={tid} className="flair-pill">
                {topicById.get(tid)?.name ?? `Topic ${tid}`}
              </span>
            ))}
          </div>
        )}

        {metaEntries.length > 0 && (
          <div className="post-details-strip">
            {metaEntries.map(([label, value], idx) => (
              <span key={label} className="detail-pair">
                {idx > 0 && <span className="meta-dot" aria-hidden="true">·</span>}
                <span className="detail-key">{label}:</span>{" "}
                <span className="detail-val">{value}</span>
              </span>
            ))}
          </div>
        )}

        <div className="post-actions">
          <button
            type="button"
            className={`action-btn ${commentsOpen ? "action-btn--active" : ""}`}
            onClick={() => setCommentsOpen((prev) => !prev)}
            aria-expanded={commentsOpen}
          >
            <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path
                d="M4 5.5A1.5 1.5 0 0 1 5.5 4h9A1.5 1.5 0 0 1 16 5.5v7A1.5 1.5 0 0 1 14.5 14H8.5l-3.5 3v-3H5.5A1.5 1.5 0 0 1 4 12.5v-7z"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinejoin="round"
              />
            </svg>
            <span className="action-num">{item.comment_count}</span>
            <span>Comments</span>
          </button>

          <button
            type="button"
            className={`action-btn ${isBookmarked ? "action-btn--active" : ""}`}
            disabled={bookmarkPending}
            onClick={() => onInteract(item.post_id, "BOOKMARK", isBookmarked)}
            aria-pressed={isBookmarked}
          >
            <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path
                d="M5.5 3.5h9a1 1 0 0 1 1 1v12L10 13.2l-5.5 3.3v-12a1 1 0 0 1 1-1z"
                fill={isBookmarked ? "currentColor" : "none"}
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinejoin="round"
              />
            </svg>
            <span>{isBookmarked ? "Saved" : "Save"}</span>
            {item.bookmark_count > 0 && (
              <span className="action-num">{item.bookmark_count}</span>
            )}
          </button>

          {devMode && (
            <button
              type="button"
              className={`action-btn ${rawOpen ? "action-btn--active" : ""}`}
              onClick={() => setRawOpen((prev) => !prev)}
              aria-expanded={rawOpen}
            >
              <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="M7 6L3.5 10 7 14M13 6l3.5 4L13 14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span>{rawOpen ? "Hide JSON" : "Raw JSON"}</span>
            </button>
          )}

          {devMode && item.isOwnPost && (
            <span className="dev-inline-id">
              pinned locally · FR-13 excludes own posts from /feed
            </span>
          )}

          {devMode && telemetryNote && (
            <span className="telemetry-note">{telemetryNote}</span>
          )}
        </div>

        {commentsOpen && (
          <div className="comments-box">
            <form className="comment-form" onSubmit={handleCommentSubmit}>
              <textarea
                className="comment-textarea"
                placeholder="Write a comment..."
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={handleCommentKeyDown}
                rows={2}
                maxLength={1000}
              />
              <div className="comment-form-actions">
                <span className="comment-hint">Ctrl+Enter to submit</span>
                <div className="comment-form-btns">
                  <button
                    type="button"
                    className="btn btn--sm btn--ghost"
                    onClick={() => setCommentsOpen(false)}
                  >
                    Close
                  </button>
                  <button
                    type="submit"
                    className="btn btn--sm btn--primary"
                    disabled={!draft.trim() || submitting}
                  >
                    {submitting ? "Posting..." : "Comment"}
                  </button>
                </div>
              </div>
            </form>

            {comments.length > 0 ? (
              <div className="comment-list">
                {comments.map((c) => (
                  <div key={c.id} className="comment-item">
                    <div className="comment-meta">
                      <span className="comment-author">u/{c.author}</span>
                      <span aria-hidden="true">·</span>
                      <span>{formatAge(c.created_at)}</span>
                    </div>
                    <p className="comment-body">{c.text}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="comment-empty-note">
                {item.comment_count > 0
                  ? `${item.comment_count} comments on this post. Showing your comments in this browser.`
                  : "No comments yet. Start the thread above."}
              </p>
            )}
          </div>
        )}

        {rawOpen && devMode && (
          <pre className="meta-drawer">
            {item.metadata
              ? JSON.stringify(item.metadata, null, 2)
              : "No JSONB metadata attached to this post."}
          </pre>
        )}

        {devMode && item.breakdown && (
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
      </div>
    </article>
  );
}
