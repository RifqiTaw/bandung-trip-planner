import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Inside docker-compose the API is reachable as http://api:8000; locally on :8000.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { '/api': apiTarget },
    // Bind mounts from Windows/macOS hosts don't deliver file events to the container.
    watch: { usePolling: Boolean(process.env.API_PROXY_TARGET) },
  },
})
