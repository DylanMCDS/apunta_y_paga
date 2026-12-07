import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// /api goes to FastAPI in dev; in the demo FastAPI serves web/dist (one process).
// envDir: the one .env lives at the repo root; only VITE_* keys ever reach the client.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  envDir: "..",
  server: { proxy: { "/api": { target: "http://127.0.0.1:8000", ws: true } } },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], globals: true },
});
