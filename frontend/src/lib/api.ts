import type {
  ActivityItem,
  DashboardOverview,
  Report,
  ReportSection,
  SettingsData,
  Template,
  TemplateAnalysis,
  User,
} from "./types";

const TOKEN_KEY = "reportforge_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (typeof window !== "undefined") {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearToken(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function authUrl(path: string): string {
  const token = getToken();
  if (!token) return path;
  const sep = path.includes("?") ? "&" : "?";
  return `${path}${sep}token=${encodeURIComponent(token)}`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...init, headers });
  if (res.status === 401) {
    clearToken();
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
    throw new Error("Session expired. Please sign in again.");
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) message = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore non-json error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  register: (body: { email: string; password: string; full_name: string; organization: string }) =>
    request<{ access_token: string; user: User }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (body: { email: string; password: string }) =>
    request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  me: () => request<User>("/api/auth/me"),

  // Dashboard
  overview: () => request<DashboardOverview>("/api/dashboard/overview"),
  activity: () => request<ActivityItem[]>("/api/dashboard/activity"),

  // Templates
  listTemplates: () => request<Template[]>("/api/templates"),
  getTemplate: (id: string) => request<Template>(`/api/templates/${id}`),
  uploadTemplate: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<Template>("/api/templates/upload", { method: "POST", body: fd });
  },
  analyzeTemplate: (id: string) =>
    request<Template>(`/api/templates/${id}/analyze`, { method: "POST" }),
  confirmTemplate: (id: string, payload: { name?: string; analysis?: TemplateAnalysis }) =>
    request<Template>(`/api/templates/${id}/confirm`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteTemplate: (id: string) =>
    request<{ ok: boolean }>(`/api/templates/${id}`, { method: "DELETE" }),

  // Reports
  listReports: () => request<Report[]>("/api/reports"),
  getReport: (id: string) => request<Report>(`/api/reports/${id}`),
  generateReport: (formData: FormData) =>
    request<Report>("/api/reports/generate", { method: "POST", body: formData }),
  updateReport: (
    id: string,
    payload: {
      title?: string;
      subtitle?: string;
      author_details?: string;
      organization_details?: string;
      date_text?: string;
      sections: ReportSection[];
      missing_info_requests?: string[];
    }
  ) =>
    request<Report>(`/api/reports/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  regenerateSection: (id: string, payload: { section_id: string; instructions: string }) =>
    request<Report>(`/api/reports/${id}/regenerate-section`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteReport: (id: string) =>
    request<{ ok: boolean }>(`/api/reports/${id}`, { method: "DELETE" }),

  // Settings
  getSettings: () => request<SettingsData>("/api/settings"),
  updateSettings: (payload: {
    ai_provider?: string;
    gemini_model?: string;
    openai_model?: string;
    gemini_api_key?: string;
    openai_api_key?: string;
    clear_gemini_key?: boolean;
    clear_openai_key?: boolean;
  }) =>
    request<SettingsData>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  testSettings: () =>
    request<{ ok: boolean; provider: string; model: string; message: string }>("/api/settings/test", {
      method: "POST",
    }),
};
