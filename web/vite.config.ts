import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  plugins: [react()],
  build: { outDir: "../site", emptyOutDir: true, chunkSizeWarningLimit: 1200 },
});
