import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development (npm run dev) API calls are forwarded to a local core-api.
// In Docker, nginx serves the built files and forwards /api to core-api.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
