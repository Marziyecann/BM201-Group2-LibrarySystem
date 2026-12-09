import path from "node:path";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Gelistirmede /api istekleri Django'ya ayni origin uzerinden iletilir; CORS gerekmez (oneri raporu 6.4).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: {
    port: 5173,
    // changeOrigin: false -> Django Host basligini localhost:5173 gorur, tarayicinin Origin'iyle ayni olur
    // ve CSRF origin kontrolu gecer. (Kisa yazim "/api": "http://..." changeOrigin'i true yapar.)
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["src/test/setup.ts"],
  },
});
