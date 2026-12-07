import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// base './' : hasil build bisa disajikan dari subfolder mana pun (nginx, pratinjau artifact).
// Saat pengembangan, /data dan /api diteruskan ke stack Docker (nginx di port 8088).
export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/data': process.env.ATRACKFIT_DEV_PROXY || 'http://localhost:8088',
      '/api': process.env.ATRACKFIT_DEV_PROXY || 'http://localhost:8088',
    },
  },
  build: { outDir: 'dist', chunkSizeWarningLimit: 1500 },
});
