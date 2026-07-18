import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// Build output goes into ../app/static so FastAPI serves the SPA in production.
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  build: {
    outDir: '../app/static',
    emptyOutDir: true,
  },
  server: {
    port: 5273,
    proxy: {
      '/v1': {
        target: 'http://localhost:8200',
        changeOrigin: true,
      },
    },
  },
})
