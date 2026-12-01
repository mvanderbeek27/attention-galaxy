import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on 5173; /ws and /api go to the backend on 8765.
// VITE_BASE sets the public path (e.g. /galaxy/); VITE_REPLAY_URL builds the static recorded replay.
export default defineConfig({
  base: process.env.VITE_BASE || '/',
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/ws': { target: 'http://localhost:8765', ws: true, changeOrigin: true },
      '/api': { target: 'http://localhost:8765', changeOrigin: true },
    },
  },
})
