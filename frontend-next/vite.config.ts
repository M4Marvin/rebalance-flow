import tailwindcss from "@tailwindcss/vite"
import { defineConfig } from "vite"

// The flow backend serves the built app in production; in dev we proxy /api
// to a locally running `flow.main:app` (uvicorn, port 8720).
export default defineConfig({
  plugins: [tailwindcss()],
  server: {
    // Bind IPv4 loopback so `tailscale serve` can proxy it; the tailnet
    // hostname must be allow-listed for the dev server to answer it.
    host: "127.0.0.1",
    allowedHosts: ["hetzner-vps.taile20745.ts.net"],
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8720",
        changeOrigin: true
      }
    }
  }
})
