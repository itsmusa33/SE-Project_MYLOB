import type {
  FeedOut,
  HubCategory,
  InteractionIn,
  InterestOut,
  LoginIn,
  PostCreatedOut,
  PostIn,
  RegisterIn,
  TokenOut,
  TopicOut,
  UserOut,
} from "./types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((entry) => {
        if (!entry || typeof entry !== "object") return String(entry);
        const item = entry as { loc?: unknown[]; msg?: string };
        const loc = Array.isArray(item.loc)
          ? item.loc.filter((part) => part !== "body").join(".")
          : "";
        return loc ? `${loc}: ${item.msg ?? "invalid"}` : (item.msg ?? "Validation error");
      })
      .join("; ");
  }
  return fallback;
}

export interface ClientConfig {
  getToken: () => string | null;
  onUnauthorized: () => void;
}

export function createApiClient(config: ClientConfig) {
  async function request<T>(
    path: string,
    init: RequestInit = {},
    auth = true,
  ): Promise<T> {
    const headers = new Headers(init.headers);
    if (init.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (auth) {
      const token = config.getToken();
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
    }

    const response = await fetch(path, { ...init, headers });
    const text = await response.text();
    let parsed: unknown = null;
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = null;
      }
    }

    if (!response.ok) {
      if (response.status === 401 && auth) {
        config.onUnauthorized();
      }
      const message = extractErrorMessage(
        parsed,
        `Request failed (${response.status})`,
      );
      throw new ApiError(response.status, message);
    }

    return parsed as T;
  }

  return {
    health(): Promise<{ status: string }> {
      return request<{ status: string }>("/health", {}, false);
    },

    listTopics(): Promise<TopicOut[]> {
      return request<TopicOut[]>("/api/v1/topics", {}, false);
    },

    register(body: RegisterIn): Promise<UserOut> {
      return request<UserOut>(
        "/api/v1/auth/register",
        { method: "POST", body: JSON.stringify(body) },
        false,
      );
    },

    login(body: LoginIn): Promise<TokenOut> {
      return request<TokenOut>(
        "/api/v1/auth/login",
        { method: "POST", body: JSON.stringify(body) },
        false,
      );
    },

    getInterests(): Promise<InterestOut[]> {
      return request<InterestOut[]>("/api/v1/users/me/interests");
    },

    replaceInterests(topicIds: number[]): Promise<InterestOut[]> {
      return request<InterestOut[]>("/api/v1/users/me/interests", {
        method: "PUT",
        body: JSON.stringify({ topic_ids: topicIds }),
      });
    },

    follow(followeeId: number): Promise<{ following: boolean }> {
      return request<{ following: boolean }>(
        `/api/v1/users/${followeeId}/follow`,
        { method: "POST" },
      );
    },

    unfollow(followeeId: number): Promise<{ following: boolean }> {
      return request<{ following: boolean }>(
        `/api/v1/users/${followeeId}/follow`,
        { method: "DELETE" },
      );
    },

    createPost(body: PostIn): Promise<PostCreatedOut> {
      return request<PostCreatedOut>("/api/v1/posts", {
        method: "POST",
        body: JSON.stringify(body),
      });
    },

    getFeed(params: {
      limit?: number;
      cursor?: string | null;
      hub?: HubCategory | null;
      debug?: boolean;
    }): Promise<FeedOut> {
      const qs = new URLSearchParams();
      if (params.limit) qs.set("limit", String(params.limit));
      if (params.cursor) qs.set("cursor", params.cursor);
      if (params.hub) qs.set("hub", params.hub);
      if (params.debug) qs.set("debug", "true");
      const query = qs.toString();
      return request<FeedOut>(`/api/v1/feed${query ? `?${query}` : ""}`);
    },

    recordInteraction(body: InteractionIn): Promise<{ status: string }> {
      return request<{ status: string }>("/api/v1/interactions", {
        method: body.remove ? "DELETE" : "POST",
        body: JSON.stringify(body),
      });
    },
  };
}

export type MylobApiClient = ReturnType<typeof createApiClient>;
