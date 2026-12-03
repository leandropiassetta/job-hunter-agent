/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The build is served by FastAPI from src/job_hunter/api/static; no Node
// server runs in production. Fixed asset names keep the versioned bundle
// reproducible and comparable in CI; the API sends Cache-Control: no-store.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../src/job_hunter/api/static",
    emptyOutDir: true,
    assetsDir: "assets",
    modulePreload: { polyfill: false },
    rollupOptions: {
      output: {
        entryFileNames: "assets/app.js",
        chunkFileNames: "assets/[name].js",
        assetFileNames: (asset) =>
          asset.names.some((name) => name.endsWith(".css"))
            ? "assets/app.css"
            : "assets/[name][extname]",
      },
    },
  },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000", "/auth": "http://127.0.0.1:8000" },
  },
  // src/tokens.test.ts reads the stylesheet as text to check token contrast.
  test: {
    css: { include: [/styles\.css/] },
  },
});
