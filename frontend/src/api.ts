const API_URL = "http://localhost:8000/api";

async function request(path: string, options: RequestInit = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...options.headers }
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json();
}

export const api = {
  login: (username: string, password: string) => request("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  me: () => request("/auth/me"),
  claims: () => request("/claims"),
  claim: (id: number) => request(`/claims/${id}`),
  dashboard: () => request("/dashboard"),
  addActivity: (id: number, body: object) => request(`/claims/${id}/activities`, { method: "POST", body: JSON.stringify(body) }),
  changeStatus: (id: number, body: object) => request(`/claims/${id}/status`, { method: "POST", body: JSON.stringify(body) }),
  importData: (kind: string) => request(`/import/${kind}`, { method: "POST" }),
  logout: () => request("/auth/logout", { method: "POST" })
};
