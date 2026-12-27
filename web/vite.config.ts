import tailwind from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

const version = /VERSION = "(.+)"/.exec(readFileSync("../kavach/__init__.py", "utf8"))![1];

export default defineConfig({
  base: "./",
  define: { __BUILD__: JSON.stringify(Date.now()), __VERSION__: JSON.stringify(version) },
  plugins: [react(), tailwind()],
  build: { outDir: "../site", emptyOutDir: true, chunkSizeWarningLimit: 1200 },
});
