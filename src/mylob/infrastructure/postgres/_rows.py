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


_HUB_BY_VALUE = {h.value: h for h in HubCategory}


def to_candidate(row) -> PostCandidate:
    (
        post_id, author_id, author_username, hub_category, title, metadata,
        like_count, comment_count, bookmark_count, created_at, tag_ids,
    ) = row
    return PostCandidate(
        post_id=post_id, author_id=author_id, author_username=author_username,
        hub_category=_HUB_BY_VALUE[hub_category], title=title, created_at=created_at,
        tag_ids=frozenset(tag_ids or ()), like_count=like_count,
        comment_count=comment_count, bookmark_count=bookmark_count,
        metadata=metadata,
    )
