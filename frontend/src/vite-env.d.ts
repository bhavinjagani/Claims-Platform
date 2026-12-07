/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Where the API lives. Defaults to /api on the same origin (proxied to FastAPI in development). */
  readonly VITE_API_URL?: string;
}
