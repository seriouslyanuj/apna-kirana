import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const { APNA_VITE_API_TARGET = 'http://localhost:8000', APNA_VITE_CACHE_DIR } = loadEnv(mode, '.', 'APNA_VITE_')
  return {
    plugins: [react()],
    cacheDir: APNA_VITE_CACHE_DIR,
    optimizeDeps: { include: ['leaflet', 'react-leaflet'] },
    server: {
      proxy: {
        '/api': APNA_VITE_API_TARGET,
        '/uploads': APNA_VITE_API_TARGET,
      },
    },
  }
})
