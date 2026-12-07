import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "../api/client";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Data is shared across screens and refreshed when the analyst comes back to the tab.
      staleTime: 30_000,
      refetchOnWindowFocus: true,
      // Retry network hiccups and server errors, not "not found" or "not allowed".
      retry: (failures, error) => !(error instanceof ApiError && error.status < 500) && failures < 2,
    },
    mutations: { retry: false },
  },
});
