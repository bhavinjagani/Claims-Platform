const API_URL = "http://localhost:8000/api";

// App registers this so an expired or revoked session sends the user back to sign-in.
let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

async function request(path: string, options: RequestInit = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    credentials: "include",
    // JSON bodies are strings; file uploads are FormData and the browser sets their multipart header.
    headers: typeof options.body === "string" ? { "Content-Type": "application/json", ...options.headers } : options.headers
  });
  // /auth/me is the startup check (401 there just means "not signed in yet"); /auth/login 401 is a wrong password.
  if (response.status === 401 && path !== "/auth/login" && path !== "/auth/me") onUnauthorized();
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json();
}

export const api = {
  login: (username: string, password: string) => request("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  me: () => request("/auth/me"),
  worklist: () => request("/worklist"),
  claims: (filters: { q?: string; status?: string } = {}) => {
    const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    const query = params.toString();
    return request(`/claims${query ? `?${query}` : ""}`);
  },
  claim: (id: number) => request(`/claims/${id}`),
  dashboard: () => request("/dashboard"),
  addActivity: (id: number, body: object) => request(`/claims/${id}/activities`, { method: "POST", body: JSON.stringify(body) }),
  correctActivity: (claimId: number, activityId: number, body: object) =>
    request(`/claims/${claimId}/activities/${activityId}`, { method: "PUT", body: JSON.stringify(body) }),
  changeStatus: (id: number, body: object) => request(`/claims/${id}/status`, { method: "POST", body: JSON.stringify(body) }),
  importFiles: (files: File[]) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    return request("/imports", { method: "POST", body: form });
  },
  importHistory: () => request("/imports"),
  logout: () => request("/auth/logout", { method: "POST" })
};
