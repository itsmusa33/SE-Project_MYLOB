"""Domain enumerations. Values match the PostgreSQL enum labels exactly."""
from enum import StrEnum


class HubCategory(StrEnum):
    ACHIEVEMENTS = "ACHIEVEMENTS"
    GROUPS = "GROUPS"
    COLLABORATIONS = "COLLABORATIONS"
    COURSES = "COURSES"
    PROJECTS = "PROJECTS"
    COMMUNITY_DISCUSSIONS = "COMMUNITY_DISCUSSIONS"
    QUESTIONS_PROBLEMS = "QUESTIONS_PROBLEMS"
    EVENTS_WORKSHOPS = "EVENTS_WORKSHOPS"


class InteractionType(StrEnum):
    IMPRESSION = "IMPRESSION"
    CLICK = "CLICK"
    LIKE = "LIKE"
    COMMENT = "COMMENT"
    BOOKMARK = "BOOKMARK"


class CandidateSource(StrEnum):
    FOLLOWED = "FOLLOWED"
    INTEREST = "INTEREST"
    TRENDING = "TRENDING"
    FALLBACK = "FALLBACK"  # added by ColdStartFallbackFilter


class FeedMode(StrEnum):
    PERSONALIZED = "personalized"
    COLD_START = "cold_start"
