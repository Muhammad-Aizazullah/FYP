import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, "../", "");

  return {
    envDir: "../",
    publicDir: "assets",
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        "/api": {
          target: env.API_PROXY_TARGET || "http://127.0.0.1:8000",
          changeOrigin: false
        },
        "/health": {
          target: env.API_PROXY_TARGET || "http://127.0.0.1:8000",
          changeOrigin: false
        }
      }
    },
    build: {
      manifest: true,
      outDir: "../backend/app/static/dist",
      emptyOutDir: true
    }
  };
});
