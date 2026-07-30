// Trim a trailing slash so a misconfigured env var (e.g. "https://host.com/")
// can't collide with paths that already start with "/" and produce "host.com//path".
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8123").replace(/\/+$/, "");

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface Preferences {
  titles: string[];
  locations: string[];
  required_skills: string[];
  nice_to_have_skills: string[];
  avoid_keywords: string[];
  search_queries: string[];
  seed_urls: string[];
  minimum_score: number;
  email_to: string | null;
  email_subject: string;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  description: string;
  salary: string;
  requirements: string[];
  apply_url: string;
  source: string;
}

export interface JobMatch {
  id: string;
  job: Job;
  keyword_score: number;
  semantic_score: number;
  final_score: number;
  reasons: string[];
  ai_summary: string | null;
  first_seen_at: string;
  last_seen_at: string;
}

export interface Run {
  id: string;
  status: "running" | "success" | "failed";
  triggered_by: "manual" | "schedule";
  scraped_count: number;
  new_count: number;
  matched_count: number;
  error: string | null;
  message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface RunDetail extends Run {
  matches: JobMatch[];
}

export interface SemanticHit {
  job: Job;
  similarity: number;
  final_score: number | null;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

export function setToken(token: string | null) {
  if (token === null) localStorage.removeItem("token");
  else localStorage.setItem("token", token);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });

  if (response.status === 401 && typeof window !== "undefined") {
    setToken(null);
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail) && body.detail[0]?.msg) {
        // FastAPI's automatic request-validation errors (422) are an array
        // of {msg, loc, ...} rather than a plain string.
        detail = body.detail[0].msg;
      }
    } catch {
      // keep statusText
    }
    throw new ApiError(response.status, detail);
  }

  return response.json();
}

export const api = {
  signup: (email: string, password: string) =>
    request<TokenResponse>("/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<{ id: string; email: string }>("/auth/me"),

  getPreferences: () => request<Preferences>("/preferences"),
  updatePreferences: (prefs: Preferences) =>
    request<Preferences>("/preferences", { method: "PUT", body: JSON.stringify(prefs) }),

  triggerRun: () => request<Run>("/runs", { method: "POST" }),
  listRuns: (limit = 20) => request<Run[]>(`/runs?limit=${limit}`),
  runDetail: (id: string) => request<RunDetail>(`/runs/${id}`),
  runStatus: (id: string) => request<Run>(`/runs/${id}/status`),

  listJobs: (params: { q?: string; min_score?: number; location?: string; limit?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.min_score !== undefined) query.set("min_score", String(params.min_score));
    if (params.location) query.set("location", params.location);
    query.set("limit", String(params.limit ?? 50));
    return request<JobMatch[]>(`/jobs?${query}`);
  },
  semanticSearch: (query: string, limit = 10) =>
    request<SemanticHit[]>(`/jobs/search?query=${encodeURIComponent(query)}&limit=${limit}`),
};
