import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // The app calls /api on its own origin; in development Vite forwards it to FastAPI.
    // Same origin means no CORS and the session cookie just works.
    proxy: { "/api": "http://localhost:8000" },
  },
  test: { environment: "node" },
});
