import { QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter } from "react-router";
import { setUnauthorizedHandler } from "../api/client";
import { sessionKey } from "../features/auth/api";
import { markSessionEnded } from "../features/auth/session";
import { queryClient } from "./queryClient";
import { AppRoutes } from "./routes";

export function App() {
  useEffect(() => {
    // The server ended the session mid-use (expired, signed out elsewhere, user disabled):
    // forget everything cached and let RequireAuth send the analyst to sign-in.
    setUnauthorizedHandler(() => {
      markSessionEnded();
      queryClient.clear();
      queryClient.setQueryData(sessionKey, null);
    });
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
