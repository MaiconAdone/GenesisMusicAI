import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em desenvolvimento, /api vai para o backend FastAPI local (uvicorn api.server:app --port 8765).
export default defineConfig({
  plugins: [react()],
  cacheDir: "../.cache/vite",
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
});
