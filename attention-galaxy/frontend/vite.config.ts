import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on 5173; /ws and /api go to the backend on 8765.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/ws': { target: 'http://localhost:8765', ws: true, changeOrigin: true },
      '/api': { target: 'http://localhost:8765', changeOrigin: true },
    },
  },
})
