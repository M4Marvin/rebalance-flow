import tailwindcss from "@tailwindcss/vite"
import { defineConfig } from "vite"

// The flow backend serves the built app in production; in dev we proxy /api
// to a locally running `flow.main:app` (uvicorn, port 8720).
export default defineConfig({
  plugins: [tailwindcss()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8720",
        changeOrigin: true
      }
    }
  }
})
