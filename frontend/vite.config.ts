
import { defineConfig } from "vite";

export default defineConfig({
  build: {
    manifest: true,
    outDir: "../backend/app/static/dist",
    emptyOutDir: true
  }
});
