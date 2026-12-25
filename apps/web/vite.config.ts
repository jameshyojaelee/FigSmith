import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const isIosMobile = process.env.VITE_OSI_MOBILE === "1";

// Tauri dev server expects a fixed port (apps/desktop/src-tauri/tauri.conf.json → devUrl).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  clearScreen: false,
  server: { port: 5173, strictPort: true },
  build: {
    outDir: isIosMobile ? "dist-ios" : "dist",
    emptyOutDir: true,
    target: ["es2022", "safari16", "chrome111", "firefox115"],
    sourcemap: false,
    chunkSizeWarningLimit: 900,
  },
  worker: { format: "es" },
  test: {
    environment: "node",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
