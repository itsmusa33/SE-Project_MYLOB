import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, createApiClient } from "./api/client";
import {
  HUB_CATEGORIES,
  type FeedItemOut,
  type FeedMode,
  type HubCategory,
  type InteractionType,
  type InterestOut,
  type PostIn,
  type TopicOut,
} from "./api/types";
import { AuthWorkspace } from "./components/AuthWorkspace";
import { CreatePostModal } from "./components/CreatePostModal";
import { FeedItemRow } from "./components/FeedItemRow";
import { HubBar } from "./components/HubBar";
import { InterestsRail } from "./components/InterestsRail";
import { Masthead } from "./components/Masthead";

const TOKEN_KEY = "mylob_jwt";
const EMAIL_KEY = "mylob_email";

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [userEmail, setUserEmail] = useState<string | null>(() => localStorage.getItem(EMAIL_KEY));
  const tokenRef = useRef(token);
  tokenRef.current = token;

  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [topics, setTopics] = useState<TopicOut[]>([]);
  const [interests, setInterests] = useState<InterestOut[]>([]);
  const [interestsSaving, setInterestsSaving] = useState(false);
  const [interestsError, setInterestsError] = useState<string | null>(null);

  const [activeHub, setActiveHub] = useState<HubCategory | null>(null);
  const [debugMode, setDebugMode] = useState(false);

  const [items, setItems] = useState<FeedItemOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [feedMode, setFeedMode] = useState<FeedMode>("personalized");
  const [recycled, setRecycled] = useState(false);
  const [cursorExpired, setCursorExpired] = useState(false);
  const [feedLoading, setFeedLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [feedError, setFeedError] = useState<string | null>(null);

  const [followedAuthors, setFollowedAuthors] = useState<Set<number>>(() => new Set());
  const [followPending, setFollowPending] = useState<Set<number>>(() => new Set());
  const [likedPosts, setLikedPosts] = useState<Set<number>>(() => new Set());
  const [bookmarkedPosts, setBookmarkedPosts] = useState<Set<number>>(() => new Set());
  const [telemetryNotes, setTelemetryNotes] = useState<Record<number, string>>({});

  const [composeOpen, setComposeOpen] = useState(false);
  const [composeBusy, setComposeBusy] = useState(false);
  const [composeError, setComposeError] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const handleSignOut = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EMAIL_KEY);
    setToken(null);
    setUserEmail(null);
    setItems([]);
    setInterests([]);
    setNextCursor(null);
    setFollowedAuthors(new Set());
    setLikedPosts(new Set());
    setBookmarkedPosts(new Set());
  }, []);

  const api = useMemo(
    () =>
      createApiClient({
        getToken: () => tokenRef.current,
        onUnauthorized: handleSignOut,
      }),
    [handleSignOut],
  );

  const topicById = useMemo(
    () => new Map(topics.map((t) => [t.id, t])),
    [topics],
  );

  useEffect(() => {
    api
      .health()
      .then((res) => setApiHealthy(res.status === "ok"))
      .catch(() => setApiHealthy(false));
    api
      .listTopics()
      .then(setTopics)
      .catch(() => setTopics([]));
  }, [api]);

  const loadFeed = useCallback(
    async (opts: { hub: HubCategory | null; debug: boolean; cursor?: string | null }) => {
      const append = Boolean(opts.cursor);
      if (append) setLoadingMore(true);
      else setFeedLoading(true);
      setFeedError(null);

      try {
        const res = await api.getFeed({
          limit: 20,
          hub: opts.hub,
          debug: opts.debug,
          cursor: opts.cursor,
        });
        setFeedMode(res.mode);
        setRecycled(res.recycled);
        setCursorExpired(res.cursor_expired);
        setNextCursor(res.next_cursor);
        if (append && !res.cursor_expired) {
          setItems((prev) => {
            const seen = new Set(prev.map((p) => p.post_id));
            return [...prev, ...res.items.filter((p) => !seen.has(p.post_id))];
          });
        } else {
          setItems(res.items);
        }
        if (opts.debug) {
          const inferredFollowed = new Set<number>();
          for (const item of res.items) {
            if (item.breakdown && item.breakdown.follow_affinity >= 1) {
              inferredFollowed.add(item.author.id);
            }
          }
          if (inferredFollowed.size > 0) {
            setFollowedAuthors((prev) => new Set([...prev, ...inferredFollowed]));
          }
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 403 && opts.debug) {
          setDebugMode(false);
          setFeedError("Score inspector is disabled on this server (MYLOB_ALLOW_FEED_DEBUG=false).");
        } else {
          setFeedError(err instanceof ApiError ? err.message : "Failed to load feed");
        }
      } finally {
        setFeedLoading(false);
        setLoadingMore(false);
      }
    },
    [api],
  );

  useEffect(() => {
    if (!token) return;
    api
      .getInterests()
      .then(setInterests)
      .catch(() => {});
  }, [api, token]);

  useEffect(() => {
    if (!token) return;
    void loadFeed({ hub: activeHub, debug: debugMode });
  }, [token, activeHub, debugMode, loadFeed]);

  function handleAuthenticated(accessToken: string, email: string) {
    localStorage.setItem(TOKEN_KEY, accessToken);
    localStorage.setItem(EMAIL_KEY, email);
    setToken(accessToken);
    setUserEmail(email);
  }

  async function handleSaveInterests(topicIds: number[]) {
    setInterestsSaving(true);
    setInterestsError(null);
    try {
      const updated = await api.replaceInterests(topicIds);
      setInterests(updated);
      setStatusNotice("Topic interests updated. Re-ranking feed.");
      await loadFeed({ hub: activeHub, debug: debugMode });
    } catch (err) {
      setInterestsError(err instanceof ApiError ? err.message : "Could not save interests");
    } finally {
      setInterestsSaving(false);
    }
  }

  async function handleToggleFollow(authorId: number) {
    const currentlyFollowed = followedAuthors.has(authorId);
    setFollowPending((prev) => new Set(prev).add(authorId));
    try {
      const res = currentlyFollowed
        ? await api.unfollow(authorId)
        : await api.follow(authorId);
      setFollowedAuthors((prev) => {
        const next = new Set(prev);
        if (res.following) next.add(authorId);
        else next.delete(authorId);
        return next;
      });
    } catch (err) {
      setFeedError(err instanceof ApiError ? err.message : "Follow update failed");
    } finally {
      setFollowPending((prev) => {
        const next = new Set(prev);
        next.delete(authorId);
        return next;
      });
    }
  }

  async function handleInteract(postId: number, type: InteractionType, remove = false) {
    try {
      await api.recordInteraction({ post_id: postId, type, remove });
      if (type === "LIKE") {
        setLikedPosts((prev) => {
          const next = new Set(prev);
          if (remove) next.delete(postId);
          else next.add(postId);
          return next;
        });
        setItems((prev) =>
          prev.map((it) =>
            it.post_id === postId
              ? { ...it, like_count: Math.max(0, it.like_count + (remove ? -1 : 1)) }
              : it,
          ),
        );
      } else if (type === "BOOKMARK") {
        setBookmarkedPosts((prev) => {
          const next = new Set(prev);
          if (remove) next.delete(postId);
          else next.add(postId);
          return next;
        });
        setItems((prev) =>
          prev.map((it) =>
            it.post_id === postId
              ? {
                  ...it,
                  bookmark_count: Math.max(0, it.bookmark_count + (remove ? -1 : 1)),
                }
              : it,
          ),
        );
      } else if (type === "COMMENT") {
        setItems((prev) =>
          prev.map((it) =>
            it.post_id === postId ? { ...it, comment_count: it.comment_count + 1 } : it,
          ),
        );
      }
      setTelemetryNotes((prev) => ({
        ...prev,
        [postId]: `202 Accepted · ${remove ? `un-${type.toLowerCase()}` : type.toLowerCase()}`,
      }));
    } catch (err) {
      setFeedError(err instanceof ApiError ? err.message : "Interaction failed");
    }
  }

  async function handleCreatePost(post: PostIn) {
    setComposeBusy(true);
    setComposeError(null);
    try {
      const created = await api.createPost(post);
      setComposeOpen(false);
      setStatusNotice(`Post #${created.id} published.`);
      await loadFeed({ hub: activeHub, debug: debugMode });
    } catch (err) {
      setComposeError(err instanceof ApiError ? err.message : "Could not publish post");
    } finally {
      setComposeBusy(false);
    }
  }

  const activeHubLabel = activeHub
    ? HUB_CATEGORIES.find((h) => h.value === activeHub)?.label ?? activeHub
    : "All hubs";

  return (
    <div className="shell">
      <Masthead
        apiHealthy={apiHealthy}
        authenticated={Boolean(token)}
        userEmail={userEmail}
        debugMode={debugMode}
        onToggleDebug={() => setDebugMode((d) => !d)}
        onOpenCompose={() => {
          setComposeError(null);
          setComposeOpen(true);
        }}
        onSignOut={handleSignOut}
      />

      {token && <HubBar activeHub={activeHub} onSelectHub={setActiveHub} />}

      <main className="main">
        <div className="container">
          {!token ? (
            <AuthWorkspace api={api} onAuthenticated={handleAuthenticated} />
          ) : (
            <div className="workspace-grid">
              <section aria-label="Personalized feed stream">
                <div className="stream-header">
                  <h1 className="stream-title">{activeHubLabel}</h1>
                  <div className="stream-meta">
                    <span
                      className={`tag-badge ${
                        feedMode === "personalized" ? "tag-badge--ok" : "tag-badge--warn"
                      }`}
                    >
                      mode: {feedMode}
                    </span>
                    {recycled && <span className="tag-badge tag-badge--warn">recycled</span>}
                    {cursorExpired && (
                      <span className="tag-badge tag-badge--warn">cursor_expired</span>
                    )}
                    <button
                      type="button"
                      className="btn btn--sm"
                      disabled={feedLoading}
                      onClick={() => void loadFeed({ hub: activeHub, debug: debugMode })}
                    >
                      Refresh
                    </button>
                  </div>
                </div>

                {statusNotice && (
                  <div className="notice">
                    <span>{statusNotice}</span>
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      onClick={() => setStatusNotice(null)}
                    >
                      Dismiss
                    </button>
                  </div>
                )}

                {feedMode === "cold_start" && interests.length === 0 && (
                  <div className="notice notice--warn">
                    Cold-start feed active. Select 3–10 interests in the right panel to switch to
                    personalized ranking.
                  </div>
                )}

                {feedError && (
                  <div className="notice notice--err" role="alert">
                    {feedError}
                  </div>
                )}

                {feedLoading ? (
                  <div aria-busy="true" aria-label="Loading feed">
                    {[1, 2, 3, 4].map((n) => (
                      <div key={n} className="skeleton-row">
                        <div className="skeleton-bar" style={{ width: "35%" }} />
                        <div className="skeleton-bar" style={{ width: "80%", height: 20 }} />
                        <div className="skeleton-bar" style={{ width: "45%" }} />
                      </div>
                    ))}
                  </div>
                ) : items.length === 0 ? (
                  <div className="empty-state">
                    No eligible posts in {activeHubLabel} within the 14-day window.
                  </div>
                ) : (
                  <ul className="feed-list">
                    {items.map((item) => (
                      <FeedItemRow
                        key={item.post_id}
                        item={item}
                        topicById={topicById}
                        isFollowed={followedAuthors.has(item.author.id)}
                        isLiked={likedPosts.has(item.post_id)}
                        isBookmarked={bookmarkedPosts.has(item.post_id)}
                        followPending={followPending.has(item.author.id)}
                        telemetryNote={telemetryNotes[item.post_id] ?? null}
                        onToggleFollow={(id) => void handleToggleFollow(id)}
                        onInteract={(pid, type, remove) =>
                          void handleInteract(pid, type, remove)
                        }
                      />
                    ))}
                  </ul>
                )}

                <div className="pagination-bar">
                  <span className="cursor-hint">
                    {items.length} shown ·{" "}
                    {nextCursor ? "60s snapshot cursor active" : "end of snapshot"}
                  </span>
                  {nextCursor && (
                    <button
                      type="button"
                      className="btn"
                      disabled={loadingMore}
                      onClick={() =>
                        void loadFeed({
                          hub: activeHub,
                          debug: debugMode,
                          cursor: nextCursor,
                        })
                      }
                    >
                      {loadingMore ? "Loading..." : "Load next page"}
                    </button>
                  )}
                </div>
              </section>

              <InterestsRail
                topics={topics}
                interests={interests}
                saving={interestsSaving}
                error={interestsError}
                onSaveInterests={handleSaveInterests}
              />
            </div>
          )}
        </div>
      </main>

      <footer className="colophon">
        <div className="container colophon-inner">
          <span>MYLOB Personalized Feed · SE-200 SEECS, NUST</span>
          <span>REST API /api/v1 · OpenAPI /docs</span>
        </div>
      </footer>

      {composeOpen && (
        <CreatePostModal
          topics={topics}
          busy={composeBusy}
          error={composeError}
          onClose={() => setComposeOpen(false)}
          onCreate={handleCreatePost}
        />
      )}
    </div>
  );
}
