import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authApi, sessionKey, User } from "./api";

export function useSession() {
  return useQuery({ queryKey: sessionKey, queryFn: authApi.me, staleTime: Infinity, retry: false });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) => authApi.login(username, password),
    onSuccess: (user) => queryClient.setQueryData<User | null>(sessionKey, user),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.logout,
    // Drop every cached response: claim data shouldn't outlive the session in memory.
    onSettled: () => {
      queryClient.clear();
      queryClient.setQueryData(sessionKey, null);
    },
  });
}

// Set when the server ends a session mid-use, so the sign-in page can say why the user is there.
let sessionEnded = false;
export const markSessionEnded = () => { sessionEnded = true; };
export function takeSessionEnded() {
  const ended = sessionEnded;
  sessionEnded = false;
  return ended;
}
