import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/backend": {
        target: process.env.BACKEND_URL ?? "http://localhost:8000",
        ws: true,
      },
    },
  },
  test: { environment: "jsdom", globals: true },
});
