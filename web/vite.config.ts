import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  define: { __BUILD__: JSON.stringify(Date.now()) },
  plugins: [react()],
  build: { outDir: "../site", emptyOutDir: true, chunkSizeWarningLimit: 1200 },
});
