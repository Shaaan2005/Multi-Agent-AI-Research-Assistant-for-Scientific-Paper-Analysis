import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the React app proxies /api to the FastAPI server (uvicorn api.server:app --port 8000)
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
