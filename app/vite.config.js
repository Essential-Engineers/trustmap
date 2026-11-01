import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base './' so the same build works served by our server and inside the Android app.
// In dev, API calls are proxied to a local server (uvicorn on :8000).
const api = ['/health', '/reports', '/lookup', '/map', '/alerts', '/challenges', '/license', '/areas', '/admin']

export default defineConfig({
  base: './',
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(api.map((p) => [p, 'http://127.0.0.1:8000'])),
  },
})
