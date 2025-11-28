// vite.config.js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { componentTagger } from "lovable-tagger";

export default defineConfig(({ mode }) => ({
  server: {
    host: "localhost",   // use 'localhost' for dev (avoid IPv6 oddness)
    port: 8080,
    // proxy API calls to your backend running on port 8000
    proxy: {
      // proxy any request starting with /generate or /results to the backend
      "/generate": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/results": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  plugins: [react(), mode === "development" && componentTagger()].filter(Boolean),
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
}));
