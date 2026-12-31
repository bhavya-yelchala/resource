import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The browser calls /api/...; Vite forwards it to FastAPI, so no CORS setup is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', rewrite: (path) => path.replace(/^\/api/, '') },
    },
  },
})
