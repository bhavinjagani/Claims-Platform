/**
 * The one place the app talks HTTP. Features build typed functions on top of these
 * helpers (see features/<feature>/api.ts); components never call fetch directly.
 */

const BASE_URL = import.meta.env.VITE_API_URL ?? "/api";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

// Set by the app so an expired or revoked session sends the user back to sign-in.
let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

// A 401 from these means "not signed in yet" or "wrong password", not "session ended".
const SESSION_CHECKS = ["/auth/me", "/auth/login"];

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, { ...init, credentials: "include" });
  if (response.status === 401 && !SESSION_CHECKS.includes(path)) onUnauthorized();
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`;
    throw new ApiError(detail, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

type Params = Record<string, string | number | undefined>;

export const http = {
  get: <T>(path: string, params?: Params) => {
    const entries = Object.entries(params ?? {}).filter(([, v]) => v !== undefined && v !== "");
    const query = new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString();
    return request<T>(query ? `${path}?${query}` : path);
  },
  post: <T>(path: string, body?: unknown) => request<T>(path, json("POST", body ?? {})),
  put: <T>(path: string, body: unknown) => request<T>(path, json("PUT", body)),
  /** File uploads: the browser sets the multipart header itself. */
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", body: form }),
};
