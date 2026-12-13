import { defineConfig, loadEnv } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, "..", "");
  return {
    plugins: [vue()],
    envDir: "..",
    server: {
      host: "127.0.0.1",
      port: 3000,
      strictPort: true,
      proxy: { "/api": env.API_PROXY || "http://127.0.0.1:5000" },
    },
  };
});
