from __future__ import annotations

from mylob.domain.model.enums import HubCategory
from mylob.domain.model.values import PostCandidate

# Shared SELECT list for every query that returns PostCandidate rows.
# Aliases: p = posts, u = users (the author). Static text only; values are bound params.
CANDIDATE_COLUMNS = """
    p.id AS post_id, p.author_id, u.username AS author_username,
    p.hub_category::text AS hub_category, p.title, p.metadata,
    p.like_count, p.comment_count, p.bookmark_count, p.created_at,
    ARRAY(SELECT pt.topic_id FROM post_topics pt WHERE pt.post_id = p.id) AS tag_ids
"""
ACTIVE_AUTHOR_JOIN = "JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL"


def to_candidate(row) -> PostCandidate:
    m = row._mapping
    return PostCandidate(
        post_id=m["post_id"], author_id=m["author_id"], author_username=m["author_username"],
        hub_category=HubCategory(m["hub_category"]), title=m["title"], created_at=m["created_at"],
        tag_ids=frozenset(m["tag_ids"] or ()), like_count=m["like_count"],
        comment_count=m["comment_count"], bookmark_count=m["bookmark_count"],
        metadata=m["metadata"],
    )
