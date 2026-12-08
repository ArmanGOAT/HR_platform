// Vite: the development server (npm run dev) and the production build (npm run build -> dist/).
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // In development the UI runs here and the gateway runs in Docker (published on 127.0.0.1:8000).
    // The proxy keeps the same "/api/..." paths as in Docker, where nginx does this job.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
