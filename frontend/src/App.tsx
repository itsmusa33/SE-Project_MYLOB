import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, createApiClient } from "./api/client";
import {
  HUB_CATEGORIES,
  type DisplayFeedItem,
  type FeedMode,
  type HubCategory,
  type InteractionType,
  type InterestOut,
  type PostComment,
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
const COMMENTS_KEY = "mylob_comments_v1";

function userScopedKey(prefix: string, email: string | null): string {
  return `${prefix}:${(email ?? "anon").toLowerCase()}`;
}

function handleLabel(email: string | null): string {
  if (!email) return "you";
  return email.includes("@") ? email.split("@")[0] : email;
}

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota errors
  }
}

function readIdSet(key: string): Set<number> {
  const arr = readJson<unknown>(key, []);
  if (!Array.isArray(arr)) return new Set();
  return new Set(arr.filter((v): v is number => typeof v === "number"));
}

function isAdminJwt(token: string | null): boolean {
  if (!token) return false;
  try {
    const parts = token.split(".");
    if (parts.length < 2) return false;
    const b64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = b64 + "=".repeat((4 - (b64.length % 4)) % 4);
    const payload = JSON.parse(atob(padded)) as { role?: unknown; roles?: unknown };
    if (payload.role === "admin") return true;
    return Array.isArray(payload.roles) && payload.roles.includes("admin");
  } catch {
    return false;
  }
}

export function App() {
  const initialEmail = localStorage.getItem(EMAIL_KEY);
  const initialToken = localStorage.getItem(TOKEN_KEY);

  const [token, setToken] = useState<string | null>(initialToken);
  const [userEmail, setUserEmail] = useState<string | null>(initialEmail);
  const tokenRef = useRef(token);
  tokenRef.current = token;

  const isAdmin = useMemo(() => isAdminJwt(token), [token]);

  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [topics, setTopics] = useState<TopicOut[]>([]);
  const [interests, setInterests] = useState<InterestOut[]>([]);
  const [interestsLoaded, setInterestsLoaded] = useState(false);
  const [interestsSaving, setInterestsSaving] = useState(false);
  const [interestsError, setInterestsError] = useState<string | null>(null);

  const [activeHub, setActiveHub] = useState<HubCategory | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [devMode, setDevMode] = useState(false);
  const [debugMode, setDebugMode] = useState(false);
  const [devDebugNote, setDevDebugNote] = useState<string | null>(null);

  const [items, setItems] = useState<DisplayFeedItem[]>([]);
  const [ownPosts, setOwnPosts] = useState<DisplayFeedItem[]>(() =>
    readJson<DisplayFeedItem[]>(userScopedKey("mylob_own_posts", initialEmail), []),
  );
  const [commentsByPost, setCommentsByPost] = useState<Record<number, PostComment[]>>(() =>
    readJson<Record<number, PostComment[]>>(COMMENTS_KEY, {}),
  );
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [feedMode, setFeedMode] = useState<FeedMode>("personalized");
  const [recycled, setRecycled] = useState(false);
  const [cursorExpired, setCursorExpired] = useState(false);
  const [feedLoading, setFeedLoading] = useState(Boolean(initialToken));
  const [loadingMore, setLoadingMore] = useState(false);
  const [feedError, setFeedError] = useState<string | null>(null);

  const [followedAuthors, setFollowedAuthors] = useState<Set<number>>(() =>
    readIdSet(userScopedKey("mylob_followed", initialEmail)),
  );
  const [followPending, setFollowPending] = useState<Set<number>>(() => new Set());
  const [likedPosts, setLikedPosts] = useState<Set<number>>(() =>
    readIdSet(userScopedKey("mylob_liked", initialEmail)),
  );
  const [bookmarkedPosts, setBookmarkedPosts] = useState<Set<number>>(() =>
    readIdSet(userScopedKey("mylob_saved", initialEmail)),
  );
  const [interactionPending, setInteractionPending] = useState<Set<string>>(() => new Set());
  const [telemetryNotes, setTelemetryNotes] = useState<Record<number, string>>({});

  const [composeOpen, setComposeOpen] = useState(false);
  const [composeBusy, setComposeBusy] = useState(false);
  const [composeError, setComposeError] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  useEffect(() => {
    writeJson(COMMENTS_KEY, commentsByPost);
  }, [commentsByPost]);

  useEffect(() => {
    if (!userEmail) return;
    writeJson(userScopedKey("mylob_own_posts", userEmail), ownPosts);
  }, [ownPosts, userEmail]);

  useEffect(() => {
    if (!userEmail) return;
    writeJson(userScopedKey("mylob_liked", userEmail), [...likedPosts]);
  }, [likedPosts, userEmail]);

  useEffect(() => {
    if (!userEmail) return;
    writeJson(userScopedKey("mylob_saved", userEmail), [...bookmarkedPosts]);
  }, [bookmarkedPosts, userEmail]);

  useEffect(() => {
    if (!userEmail) return;
    writeJson(userScopedKey("mylob_followed", userEmail), [...followedAuthors]);
  }, [followedAuthors, userEmail]);

  const handleSignOut = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EMAIL_KEY);
    setToken(null);
    setUserEmail(null);
    setItems([]);
    setOwnPosts([]);
    setInterests([]);
    setInterestsLoaded(false);
    setNextCursor(null);
    setSearchQuery("");
    setDebugMode(false);
    setDevDebugNote(null);
    setFollowedAuthors(new Set());
    setLikedPosts(new Set());
    setBookmarkedPosts(new Set());
    setInteractionPending(new Set());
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
      if (!opts.debug) setDevDebugNote(null);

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
          setDevDebugNote("?debug=true breakdown active");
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
          setDevDebugNote(err.message || "Admin role required for ?debug=true output.");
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
    setInterestsLoaded(false);
    api
      .getInterests()
      .then((res) => setInterests(res))
      .catch(() => {})
      .finally(() => setInterestsLoaded(true));
  }, [api, token]);

  useEffect(() => {
    if (!token) return;
    void loadFeed({ hub: activeHub, debug: debugMode });
  }, [token, activeHub, debugMode, loadFeed]);

  function handleSelectHub(hub: HubCategory | null) {
    setActiveHub(hub);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleToggleDevMode() {
    setDevMode((prev) => {
      if (prev) {
        setDebugMode(false);
        setDevDebugNote(null);
      }
      return !prev;
    });
  }

  function handleAuthenticated(accessToken: string, email: string) {
    localStorage.setItem(TOKEN_KEY, accessToken);
    localStorage.setItem(EMAIL_KEY, email);
    setOwnPosts(readJson<DisplayFeedItem[]>(userScopedKey("mylob_own_posts", email), []));
    setLikedPosts(readIdSet(userScopedKey("mylob_liked", email)));
    setBookmarkedPosts(readIdSet(userScopedKey("mylob_saved", email)));
    setFollowedAuthors(readIdSet(userScopedKey("mylob_followed", email)));
    setFeedLoading(true);
    setInterestsLoaded(false);
    setToken(accessToken);
    setUserEmail(email);
  }

  async function handleSaveInterests(topicIds: number[]) {
    setInterestsSaving(true);
    setInterestsError(null);
    try {
      const updated = await api.replaceInterests(topicIds);
      setInterests(updated);
      setStatusNotice("Topics updated.");
      await loadFeed({ hub: activeHub, debug: debugMode });
    } catch (err) {
      setInterestsError(err instanceof ApiError ? err.message : "Could not save topics");
    } finally {
      setInterestsSaving(false);
    }
  }

  async function handleToggleFollow(authorId: number) {
    if (authorId <= 0) return;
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

  function updateCounter(
    postId: number,
    field: "like_count" | "bookmark_count" | "comment_count",
    delta: number,
  ) {
    const patch = (list: DisplayFeedItem[]) =>
      list.map((it) =>
        it.post_id === postId
          ? { ...it, [field]: Math.max(0, it[field] + delta) }
          : it,
      );
    setItems(patch);
    setOwnPosts(patch);
  }

  async function handleInteract(postId: number, type: InteractionType, remove = false) {
    const lockKey = `${postId}:${type}`;
    const isToggle = type === "LIKE" || type === "BOOKMARK";
    if (isToggle && interactionPending.has(lockKey)) return;

    if (isToggle) {
      setInteractionPending((prev) => new Set(prev).add(lockKey));
    }
    try {
      await api.recordInteraction({ post_id: postId, type, remove });
      if (type === "LIKE") {
        setLikedPosts((prev) => {
          const next = new Set(prev);
          if (remove) next.delete(postId);
          else next.add(postId);
          return next;
        });
        updateCounter(postId, "like_count", remove ? -1 : 1);
      } else if (type === "BOOKMARK") {
        setBookmarkedPosts((prev) => {
          const next = new Set(prev);
          if (remove) next.delete(postId);
          else next.add(postId);
          return next;
        });
        updateCounter(postId, "bookmark_count", remove ? -1 : 1);
      } else if (type === "COMMENT") {
        updateCounter(postId, "comment_count", 1);
      }
      setTelemetryNotes((prev) => ({
        ...prev,
        [postId]: `202 Accepted · ${remove ? `un-${type.toLowerCase()}` : type.toLowerCase()}`,
      }));
    } catch (err) {
      setFeedError(err instanceof ApiError ? err.message : "Action failed");
    } finally {
      if (isToggle) {
        setInteractionPending((prev) => {
          const next = new Set(prev);
          next.delete(lockKey);
          return next;
        });
      }
    }
  }

  async function handleAddComment(postId: number, text: string) {
    try {
      await api.recordInteraction({ post_id: postId, type: "COMMENT", remove: false });
      const newComment: PostComment = {
        id: `${postId}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        author: handleLabel(userEmail),
        text,
        created_at: new Date().toISOString(),
      };
      setCommentsByPost((prev) => ({
        ...prev,
        [postId]: [...(prev[postId] ?? []), newComment],
      }));
      updateCounter(postId, "comment_count", 1);
      setTelemetryNotes((prev) => ({
        ...prev,
        [postId]: "202 Accepted · comment",
      }));
    } catch (err) {
      setFeedError(err instanceof ApiError ? err.message : "Could not post comment");
      throw err;
    }
  }

  async function handleCreatePost(post: PostIn) {
    setComposeBusy(true);
    setComposeError(null);
    try {
      const created = await api.createPost(post);
      const localItem: DisplayFeedItem = {
        post_id: created.id,
        title: post.title,
        body: post.body,
        hub_category: post.hub_category,
        tag_ids: [...post.topic_ids],
        author: { id: -1, username: handleLabel(userEmail) },
        created_at: created.created_at,
        like_count: 0,
        comment_count: 0,
        bookmark_count: 0,
        metadata: post.metadata ?? null,
        score: null,
        breakdown: null,
        sources: null,
        isOwnPost: true,
      };
      setOwnPosts((prev) => [
        localItem,
        ...prev.filter((p) => p.post_id !== localItem.post_id),
      ]);
      setComposeOpen(false);
      setStatusNotice("Post published and pinned to the top of your feed.");
      if (activeHub !== null && activeHub !== post.hub_category) {
        setActiveHub(post.hub_category);
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setComposeError(err instanceof ApiError ? err.message : "Could not publish post");
    } finally {
      setComposeBusy(false);
    }
  }

  const activeHubInfo = activeHub
    ? HUB_CATEGORIES.find((h) => h.value === activeHub) ?? null
    : null;
  const activeHubLabel = activeHubInfo ? activeHubInfo.label : "Home";

  const mergedItems = useMemo(() => {
    const matchingOwn = ownPosts.filter(
      (p) => activeHub === null || p.hub_category === activeHub,
    );
    const ownIds = new Set(matchingOwn.map((p) => p.post_id));
    return [...matchingOwn, ...items.filter((it) => !ownIds.has(it.post_id))];
  }, [ownPosts, items, activeHub]);

  const trimmedQuery = searchQuery.trim().toLowerCase();
  const visibleItems = useMemo(() => {
    if (!trimmedQuery) return mergedItems;
    return mergedItems.filter((item) => {
      const hubText =
        HUB_CATEGORIES.find((h) => h.value === item.hub_category)?.label.toLowerCase() ?? "";
      const hubSlug =
        HUB_CATEGORIES.find((h) => h.value === item.hub_category)?.slug.toLowerCase() ?? "";
      const tagsText = item.tag_ids
        .map((id) => topicById.get(id)?.name.toLowerCase() ?? "")
        .join(" ");
      const metaText = item.metadata
        ? Object.values(item.metadata)
            .map((v) => String(v).toLowerCase())
            .join(" ")
        : "";
      return (
        item.title.toLowerCase().includes(trimmedQuery) ||
        (item.body ?? "").toLowerCase().includes(trimmedQuery) ||
        item.author.username.toLowerCase().includes(trimmedQuery) ||
        hubText.includes(trimmedQuery) ||
        hubSlug.includes(trimmedQuery) ||
        tagsText.includes(trimmedQuery) ||
        metaText.includes(trimmedQuery)
      );
    });
  }, [mergedItems, trimmedQuery, topicById]);

  const userInitial = userEmail ? userEmail.slice(0, 1).toUpperCase() : "M";

  return (
    <div className="shell">
      <Masthead
        authenticated={Boolean(token)}
        userEmail={userEmail}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        devMode={devMode}
        onToggleDevMode={handleToggleDevMode}
        onGoHome={() => handleSelectHub(null)}
        onOpenCompose={() => {
          setComposeError(null);
          setComposeOpen(true);
        }}
        onSignOut={handleSignOut}
      />

      <main className="main">
        {!token ? (
          <div className="auth-container">
            {devMode && (
              <div className="dev-bar" style={{ marginBottom: 20 }}>
                <div className="dev-bar-row">
                  <span className="dev-badge">DEV OPTIONS</span>
                  <span className={`dev-chip ${apiHealthy ? "dev-chip--ok" : apiHealthy === false ? "dev-chip--err" : ""}`}>
                    health: {apiHealthy === true ? "ok" : apiHealthy === false ? "offline" : "checking"}
                  </span>
                  <span className="dev-text">API: /api/v1 · Docs: /docs</span>
                </div>
              </div>
            )}
            <AuthWorkspace
              api={api}
              devMode={devMode}
              onAuthenticated={handleAuthenticated}
            />
          </div>
        ) : (
          <div className="reddit-layout">
            <HubBar activeHub={activeHub} onSelectHub={handleSelectHub} />

            <section className="feed-column" aria-label="Community feed">
              {devMode && (
                <div className="dev-bar" aria-label="Developer diagnostics">
                  <div className="dev-bar-row">
                    <span className="dev-badge">DEV</span>
                    <span className={`dev-chip ${apiHealthy ? "dev-chip--ok" : apiHealthy === false ? "dev-chip--err" : ""}`}>
                      api: {apiHealthy === true ? "ok" : apiHealthy === false ? "offline" : "checking"}
                    </span>
                    <span className={`dev-chip ${feedMode === "personalized" ? "dev-chip--ok" : "dev-chip--warn"}`}>
                      mode: {feedMode}
                    </span>
                    {recycled && <span className="dev-chip dev-chip--warn">recycled</span>}
                    {cursorExpired && <span className="dev-chip dev-chip--warn">cursor_expired</span>}
                    <span className="dev-chip">
                      cursor: {nextCursor ? "60s snapshot" : "end"}
                    </span>
                    <button
                      type="button"
                      className={`dev-action-btn ${debugMode ? "dev-action-btn--on" : ""}`}
                      disabled={!isAdmin && !debugMode}
                      title={!isAdmin ? "Admin JWT role required for ?debug=true" : "Toggle server score breakdown"}
                      onClick={() => setDebugMode((d) => !d)}
                      aria-pressed={debugMode}
                    >
                      {isAdmin ? `?debug=${debugMode ? "true" : "false"}` : "?debug=true (admin only)"}
                    </button>
                  </div>
                  <div className="dev-bar-meta">
                    <span>Score = 0.40 Interest + 0.25 Recency(48h) + 0.20 Engagement + 0.15 Follow</span>
                    <span>Caps: 2/hub run · 3/author per 20</span>
                    {devDebugNote && <span className="dev-note">{devDebugNote}</span>}
                  </div>
                </div>
              )}

              <div className="compose-bar">
                <span className="compose-avatar" aria-hidden="true">{userInitial}</span>
                <button
                  type="button"
                  className="compose-input-btn"
                  onClick={() => {
                    setComposeError(null);
                    setComposeOpen(true);
                  }}
                >
                  Create a post in {activeHubInfo ? activeHubInfo.slug : "a hub"}...
                </button>
              </div>

              <div className="feed-header">
                <div className="feed-header-left">
                  <h1 className="feed-heading">
                    {activeHubInfo ? activeHubInfo.slug : "Home"}
                  </h1>
                  {activeHubInfo && (
                    <span className="feed-subheading">{activeHubInfo.label}</span>
                  )}
                </div>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  disabled={feedLoading}
                  onClick={() => void loadFeed({ hub: activeHub, debug: debugMode })}
                >
                  Refresh
                </button>
              </div>

              {trimmedQuery && (
                <div className="search-banner">
                  <span>
                    Showing <strong>{visibleItems.length}</strong> matching{" "}
                    {visibleItems.length === 1 ? "post" : "posts"} for “{searchQuery.trim()}”
                  </span>
                  <div className="search-banner-actions">
                    {nextCursor && (
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={loadingMore}
                        onClick={() =>
                          void loadFeed({
                            hub: activeHub,
                            debug: debugMode,
                            cursor: nextCursor,
                          })
                        }
                      >
                        {loadingMore ? "Loading..." : "Load more to search"}
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      onClick={() => setSearchQuery("")}
                    >
                      Clear search
                    </button>
                  </div>
                </div>
              )}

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

              {interestsLoaded && feedMode === "cold_start" && interests.length === 0 && (
                <div className="notice notice--warn">
                  Pick 3–10 topics in the right sidebar to personalize your feed.
                </div>
              )}

              {feedError && (
                <div className="notice notice--err" role="alert">
                  {feedError}
                </div>
              )}

              {feedLoading ? (
                <div className="feed-stack" aria-busy="true" aria-label="Loading posts">
                  {[1, 2, 3, 4].map((n) => (
                    <div key={n} className="skeleton-card">
                      <div className="skeleton-bar" style={{ width: "30%" }} />
                      <div className="skeleton-bar" style={{ width: "78%", height: 18 }} />
                      <div className="skeleton-bar" style={{ width: "42%" }} />
                    </div>
                  ))}
                </div>
              ) : visibleItems.length === 0 ? (
                <div className="empty-card">
                  {trimmedQuery ? (
                    <>
                      No loaded posts match “{searchQuery.trim()}”.{" "}
                      <button
                        type="button"
                        className="inline-link-btn"
                        onClick={() => setSearchQuery("")}
                      >
                        Clear search
                      </button>
                    </>
                  ) : (
                    <>No recent posts in {activeHubLabel} right now.</>
                  )}
                </div>
              ) : (
                <div className="feed-stack">
                  {visibleItems.map((item) => (
                    <FeedItemRow
                      key={item.post_id}
                      item={item}
                      topicById={topicById}
                      comments={commentsByPost[item.post_id] ?? []}
                      isFollowed={followedAuthors.has(item.author.id)}
                      isLiked={likedPosts.has(item.post_id)}
                      isBookmarked={bookmarkedPosts.has(item.post_id)}
                      followPending={followPending.has(item.author.id)}
                      likePending={interactionPending.has(`${item.post_id}:LIKE`)}
                      bookmarkPending={interactionPending.has(`${item.post_id}:BOOKMARK`)}
                      devMode={devMode}
                      telemetryNote={telemetryNotes[item.post_id] ?? null}
                      onSelectHub={handleSelectHub}
                      onToggleFollow={(id) => void handleToggleFollow(id)}
                      onInteract={(pid, type, remove) =>
                        void handleInteract(pid, type, remove)
                      }
                      onAddComment={handleAddComment}
                    />
                  ))}
                </div>
              )}

              {!trimmedQuery && (
                <div className="pagination-bar">
                  <span className="count-label">
                    {mergedItems.length} {mergedItems.length === 1 ? "post" : "posts"} loaded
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
                      {loadingMore ? "Loading..." : "Load more posts"}
                    </button>
                  )}
                </div>
              )}
            </section>

            <InterestsRail
              topics={topics}
              interests={interests}
              interestsLoaded={interestsLoaded}
              saving={interestsSaving}
              error={interestsError}
              devMode={devMode}
              onOpenCompose={() => {
                setComposeError(null);
                setComposeOpen(true);
              }}
              onSaveInterests={handleSaveInterests}
            />
          </div>
        )}
      </main>

      <footer className="footer">
        <div className="footer-inner">
          <span>MYLOB · Campus Community Feed</span>
          {devMode && (
            <span className="footer-dev">REST /api/v1 · OpenAPI /docs</span>
          )}
        </div>
      </footer>

      {composeOpen && (
        <CreatePostModal
          topics={topics}
          defaultHub={activeHub ?? "PROJECTS"}
          busy={composeBusy}
          error={composeError}
          devMode={devMode}
          onClose={() => setComposeOpen(false)}
          onCreate={handleCreatePost}
        />
      )}
    </div>
  );
}
