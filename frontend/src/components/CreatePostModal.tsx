import { useEffect, useState, type FormEvent } from "react";
import { HUB_CATEGORIES, type HubCategory, type PostIn, type TopicOut } from "../api/types";

interface CreatePostModalProps {
  topics: TopicOut[];
  defaultHub: HubCategory;
  busy: boolean;
  error: string | null;
  devMode: boolean;
  onClose: () => void;
  onCreate: (post: PostIn) => Promise<void>;
}

export function CreatePostModal({
  topics,
  defaultHub,
  busy,
  error,
  devMode,
  onClose,
  onCreate,
}: CreatePostModalProps) {
  const [hub, setHub] = useState<HubCategory>(defaultHub);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [tagIds, setTagIds] = useState<number[]>([]);
  const [metaText, setMetaText] = useState("");
  const [localErr, setLocalErr] = useState<string | null>(null);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  function toggleTag(id: number) {
    setTagIds((prev) =>
      prev.includes(id)
        ? prev.filter((t) => t !== id)
        : prev.length < 5
          ? [...prev, id]
          : prev,
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLocalErr(null);
    let metadata: Record<string, unknown> | null = null;
    if (devMode && metaText.trim()) {
      try {
        const parsed = JSON.parse(metaText);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          setLocalErr("Metadata must be a JSON object, e.g. {\"repo\": \"https://...\"}");
          return;
        }
        metadata = parsed as Record<string, unknown>;
      } catch {
        setLocalErr("Metadata is not valid JSON");
        return;
      }
    }

    await onCreate({
      hub_category: hub,
      title: title.trim(),
      body: body.trim(),
      topic_ids: tagIds,
      metadata,
    });
  }

  const displayError = localErr ?? error;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="compose-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-panel">
        <div className="modal-head">
          <h2 id="compose-modal-title" className="modal-title">
            Publish post
          </h2>
          <button type="button" className="btn btn--sm btn--ghost" onClick={onClose}>
            Close
          </button>
        </div>

        {displayError && (
          <div className="notice notice--err" style={{ marginBottom: 14 }} role="alert">
            {displayError}
          </div>
        )}

        <form className="form-stack" onSubmit={handleSubmit}>
          <label className="field">
            <span className="field-label">Hub category</span>
            <select
              className="select"
              value={hub}
              onChange={(e) => setHub(e.target.value as HubCategory)}
            >
              {HUB_CATEGORIES.map((h) => (
                <option key={h.value} value={h.value}>
                  {h.label}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            <span className="field-label">
              <span>Title</span>
              <span className="count-mono">{title.length}/200</span>
            </span>
            <input
              className="input"
              type="text"
              required
              maxLength={200}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Concise, descriptive headline"
            />
          </label>

          <label className="field">
            <span className="field-label">Body</span>
            <textarea
              className="textarea"
              required
              rows={4}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write the post body..."
            />
          </label>

          <div className="field">
            <span className="field-label">
              <span>Topic tags (0–5)</span>
              <span className="count-mono">{tagIds.length}/5</span>
            </span>
            <div className="topic-pills-wrap">
              {topics.map((t) => {
                const active = tagIds.includes(t.id);
                return (
                  <button
                    key={t.id}
                    type="button"
                    className={`topic-pill-btn ${active ? "topic-pill-btn--selected" : ""}`}
                    onClick={() => toggleTag(t.id)}
                  >
                    {t.name}
                  </button>
                );
              })}
            </div>
          </div>

          {devMode && (
            <label className="field">
              <span className="field-label">
                <span>Optional JSONB metadata</span>
                <span>JSON object</span>
              </span>
              <input
                className="input"
                type="text"
                value={metaText}
                onChange={(e) => setMetaText(e.target.value)}
                placeholder='{"repo": "https://github.com/example/project"}'
              />
            </label>
          )}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
            <button type="button" className="btn btn--ghost" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn--primary" disabled={busy}>
              {busy ? "Publishing..." : "Publish post"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
