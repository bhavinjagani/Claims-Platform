import { ApiError, http } from "../../api/client";

export type User = { id: number; username: string; display_name: string };

export const sessionKey = ["session"] as const;

export const authApi = {
  /** The signed-in user, or null when there is no valid session. */
  me: () =>
    http.get<User>("/auth/me").catch((error) => {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }),
  login: (username: string, password: string) => http.post<User>("/auth/login", { username, password }),
  logout: () => http.post<{ ok: boolean }>("/auth/logout"),
};
