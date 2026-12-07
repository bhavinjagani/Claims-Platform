import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // The app calls /api on its own origin; in development Vite forwards it to FastAPI.
    // Same origin means no CORS and the session cookie just works.
    // BACKEND_PORT: set by ../start.sh when the backend runs on another port.
    proxy: { "/api": `http://localhost:${process.env.BACKEND_PORT ?? 8000}` },
  },
  test: { environment: "node" },
});
