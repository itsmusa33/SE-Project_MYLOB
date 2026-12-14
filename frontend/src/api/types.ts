export type HubCategory =
  | "ACHIEVEMENTS"
  | "GROUPS"
  | "COLLABORATIONS"
  | "COURSES"
  | "PROJECTS"
  | "COMMUNITY_DISCUSSIONS"
  | "QUESTIONS_PROBLEMS"
  | "EVENTS_WORKSHOPS";

export const HUB_CATEGORIES: readonly { value: HubCategory; label: string; short: string }[] = [
  { value: "PROJECTS", label: "Projects", short: "Projects" },
  { value: "COURSES", label: "Courses", short: "Courses" },
  { value: "COLLABORATIONS", label: "Collaborations", short: "Collaborations" },
  { value: "ACHIEVEMENTS", label: "Achievements", short: "Achievements" },
  { value: "QUESTIONS_PROBLEMS", label: "Questions & Problems", short: "Questions" },
  { value: "COMMUNITY_DISCUSSIONS", label: "Community Discussions", short: "Discussions" },
  { value: "GROUPS", label: "Groups", short: "Groups" },
  { value: "EVENTS_WORKSHOPS", label: "Events & Workshops", short: "Events" },
] as const;

export type InteractionType =
  | "IMPRESSION"
  | "CLICK"
  | "LIKE"
  | "COMMENT"
  | "BOOKMARK";

export type FeedMode = "personalized" | "cold_start";

export interface UserOut {
  id: number;
  email: string;
  username: string;
  display_name: string;
}

export interface TokenOut {
  access_token: string;
  token_type: string;
}

export interface TopicOut {
  id: number;
  slug: string;
  name: string;
}

export interface InterestOut {
  topic_id: number;
  affinity: number;
}

export interface AuthorOut {
  id: number;
  username: string;
}

export interface ScoreBreakdownOut {
  interest: number;
  recency: number;
  engagement: number;
  follow_affinity: number;
  total: number;
}

export interface FeedItemOut {
  post_id: number;
  title: string;
  hub_category: HubCategory;
  tag_ids: number[];
  author: AuthorOut;
  created_at: string;
  like_count: number;
  comment_count: number;
  bookmark_count: number;
  metadata: Record<string, unknown> | null;
  score: number | null;
  breakdown: ScoreBreakdownOut | null;
  sources: string[] | null;
}

export interface FeedOut {
  items: FeedItemOut[];
  next_cursor: string | null;
  mode: FeedMode;
  recycled: boolean;
  cursor_expired: boolean;
}

export interface PostCreatedOut {
  id: number;
  created_at: string;
}

export interface RegisterIn {
  email: string;
  username: string;
  display_name: string;
  password: string;
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface PostIn {
  hub_category: HubCategory;
  title: string;
  body: string;
  topic_ids: number[];
  metadata?: Record<string, unknown> | null;
}

export interface InteractionIn {
  post_id: number;
  type: InteractionType;
  remove?: boolean;
}
